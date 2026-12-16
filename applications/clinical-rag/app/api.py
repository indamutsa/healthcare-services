import json
import logging
import re
from collections.abc import AsyncIterator
from contextlib import ExitStack, asynccontextmanager
from datetime import timedelta
from threading import Lock
from time import perf_counter
from typing import Annotated
from uuid import uuid4

import psycopg
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request, Response
from langgraph.checkpoint.postgres import PostgresSaver
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool, PoolTimeout
from pydantic import BaseModel, StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.auth import AuthenticationError, InvalidUserError, authenticate, principal_id, scoped_thread_key
from app.evals import build_groundedness_judge, evaluate
from app.graph import Source, build_graph
from app.readiness import Revision, evaluate_readiness
from app.sql_tool import create_reader_engine
from app.tracing import configure_tracing
from app.typed_agents import Route, build_agents
from common.config import get_settings

logger = logging.getLogger(__name__)

_CHECKPOINT_CONNECT_TIMEOUT_SECONDS = 5
REQUESTS = Counter("clinical_rag_requests_total", "Clinical RAG API requests", ["endpoint", "status"])
LATENCY = Histogram("clinical_rag_request_duration_seconds", "Clinical RAG API request latency", ["endpoint"])
ROUTES = Counter("clinical_rag_routes_total", "Completed question routes", ["route"])

AskQuestion = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
_REVISION_TABLE = "ingest_revision"
_QUALIFIED_NAME = re.compile(r"^[a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]*$")
AskThreadID = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]


class AskRequest(BaseModel):
    question: AskQuestion
    thread_id: AskThreadID | None = None


class AskResponse(BaseModel):
    answer: str
    route: Route
    sql: str | None
    sources: list[Source]
    trace_id: str | None
    thread_id: str


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    if not settings.rag_api_token:
        raise ValueError("RAG_API_TOKEN must be set; /ask does not run without bearer authentication")
    with ExitStack() as stack:
        engine = create_reader_engine(settings)
        stack.callback(engine.dispose)
        checkpoints = stack.enter_context(ConnectionPool(
            settings.agent_state_dsn(),
            kwargs={
                "autocommit": True,
                "row_factory": dict_row,
                "connect_timeout": _CHECKPOINT_CONNECT_TIMEOUT_SECONDS,
                "prepare_threshold": 0,
            },
            open=False,
        ))
        saver = PostgresSaver(checkpoints)
        saver.setup()
        tracing = stack.enter_context(configure_tracing(settings))
        router, sql_writer = build_agents(settings)
        app.state.graph = await build_graph(settings, saver, engine, tracing, router, sql_writer)
        app.state.tracing = tracing
        app.state.judge = build_groundedness_judge(router.model) if settings.eval_enabled and tracing.client else None
        app.state.reader_engine = engine
        app.state.checkpoints = checkpoints
        app.state.settings = settings
        app.state.active_threads = set()
        app.state.thread_lock = Lock()
        yield


app = FastAPI(title="Clinical RAG API", lifespan=lifespan)


@app.middleware("http")
async def record_metrics(request: Request, call_next):
    endpoint = request.url.path
    if endpoint not in {"/ask", "/health", "/ready"}:
        return await call_next(request)
    started = perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        REQUESTS.labels(endpoint=endpoint, status=status_code).inc()
        LATENCY.labels(endpoint=endpoint).observe(perf_counter() - started)


@app.post("/ask", response_model=AskResponse)
def ask(
    payload: AskRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    authorization: Annotated[str | None, Header()] = None,
    x_user: Annotated[str | None, Header()] = None,
) -> AskResponse:
    state = request.app.state
    try:
        token = authenticate(authorization, state.settings.rag_api_token)
        principal = principal_id(token, x_user)
    except AuthenticationError:
        raise HTTPException(
            status_code=401, detail="Valid bearer authentication is required.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
    except InvalidUserError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None

    thread_id = payload.thread_id or str(uuid4())
    # The checkpointer only sees the principal-scoped key, so another principal who guesses
    # a thread ID reads and continues a different, empty thread.
    thread_key = scoped_thread_key(principal, thread_id)
    with state.thread_lock:
        if thread_key in state.active_threads:
            raise HTTPException(status_code=409, detail="A question is already running on this thread.")
        state.active_threads.add(thread_key)

    try:
        with state.tracing.request() as trace_id:
            result = state.graph.invoke(
                {"question": payload.question},
                config={
                    "configurable": {"thread_id": thread_key},
                    "callbacks": state.tracing.callbacks(),
                },
            )
    except Exception as exc:
        logger.error("Clinical RAG request failed (%s)", type(exc).__name__)
        raise HTTPException(status_code=502, detail="The question could not be processed.") from exc
    finally:
        with state.thread_lock:
            state.active_threads.discard(thread_key)

    ROUTES.labels(route=result["route"]).inc()
    if trace_id is not None and state.judge is not None:
        background_tasks.add_task(evaluate, result, trace_id, state.tracing, state.judge)
    return AskResponse(
        answer=result["answer"], route=result["route"],
        sql=result["sql_result"]["sql"] if result["sql_result"] else None,
        sources=result["sources"], trace_id=trace_id, thread_id=thread_id,
    )


@app.get("/health")
def health(request: Request) -> dict[str, str]:
    """Liveness and database connectivity only. Data readiness is reported by /ready."""
    try:
        with request.app.state.reader_engine.connect() as conn:
            conn.exec_driver_sql("SELECT 1")
        with request.app.state.checkpoints.connection(timeout=_CHECKPOINT_CONNECT_TIMEOUT_SECONDS) as conn:
            conn.execute("SELECT 1")
    except (SQLAlchemyError, psycopg.Error, PoolTimeout) as exc:
        raise HTTPException(status_code=503, detail="A clinical RAG database is unavailable.") from exc
    return {"status": "ok"}


def _read_revision(conn, schema: str) -> Revision | None:
    exists = conn.execute(
        text("SELECT to_regclass(:name)"), {"name": f"{schema}.{_REVISION_TABLE}"},
    ).scalar()
    if exists is None:
        return None
    row = conn.execute(
        text(f"SELECT completed_at, table_counts FROM {schema}.{_REVISION_TABLE} ORDER BY completed_at DESC LIMIT 1"),
    ).first()
    if row is None:
        return None
    counts = row[1] if isinstance(row[1], dict) else json.loads(row[1])
    return Revision(completed_at=row[0], counts={str(name): int(count) for name, count in counts.items()})


@app.get("/ready")
def ready(request: Request) -> dict[str, object]:
    """Report whether the published revision is fresh and the live tables match it."""
    state = request.app.state
    settings = state.settings
    try:
        with state.reader_engine.connect() as conn:
            revision = _read_revision(conn, settings.vector_schema)
            live_counts: dict[str, int] = {}
            for name in (revision.counts if revision else {}):
                if not _QUALIFIED_NAME.match(name):
                    continue
                exists = conn.execute(text("SELECT to_regclass(:name)"), {"name": name}).scalar()
                if exists is not None:
                    live_counts[name] = conn.execute(text(f"SELECT count(*) FROM {name}")).scalar_one()
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="A clinical RAG database is unavailable.") from exc

    problems = evaluate_readiness(revision, live_counts, timedelta(hours=settings.ready_max_age_hours))
    if problems:
        raise HTTPException(status_code=503, detail={"status": "not_ready", "problems": problems})
    return {"status": "ready", "revision_completed_at": revision.completed_at.isoformat(), "row_counts": live_counts}


@app.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return Response(content=generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})
