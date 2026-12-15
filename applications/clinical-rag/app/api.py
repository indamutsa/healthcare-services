import logging
from collections.abc import AsyncIterator
from contextlib import ExitStack, asynccontextmanager
from threading import Lock
from time import perf_counter
from typing import Annotated
from uuid import uuid4

import psycopg
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request, Response
from langgraph.checkpoint.postgres import PostgresSaver
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool, PoolTimeout
from pydantic import BaseModel, StringConstraints
from sqlalchemy.exc import SQLAlchemyError

from app.evals import build_groundedness_judge, evaluate
from app.graph import Source, build_graph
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
        app.state.active_threads = set()
        app.state.thread_lock = Lock()
        yield


app = FastAPI(title="Clinical RAG API", lifespan=lifespan)


@app.middleware("http")
async def record_metrics(request: Request, call_next):
    endpoint = request.url.path
    if endpoint not in {"/ask", "/health"}:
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
def ask(payload: AskRequest, request: Request, background_tasks: BackgroundTasks) -> AskResponse:
    state = request.app.state
    thread_id = payload.thread_id or str(uuid4())
    with state.thread_lock:
        if thread_id in state.active_threads:
            raise HTTPException(status_code=409, detail="A question is already running on this thread.")
        state.active_threads.add(thread_id)

    try:
        with state.tracing.request() as trace_id:
            result = state.graph.invoke(
                {"question": payload.question},
                config={
                    "configurable": {"thread_id": thread_id},
                    "callbacks": state.tracing.callbacks(),
                },
            )
    except Exception as exc:
        logger.error("Clinical RAG request failed (%s)", type(exc).__name__)
        raise HTTPException(status_code=502, detail="The question could not be processed.") from exc
    finally:
        with state.thread_lock:
            state.active_threads.remove(thread_id)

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
    try:
        with request.app.state.reader_engine.connect() as conn:
            conn.exec_driver_sql("SELECT 1")
        with request.app.state.checkpoints.connection(timeout=_CHECKPOINT_CONNECT_TIMEOUT_SECONDS) as conn:
            conn.execute("SELECT 1")
    except (SQLAlchemyError, psycopg.Error, PoolTimeout) as exc:
        raise HTTPException(status_code=503, detail="A clinical RAG database is unavailable.") from exc
    return {"status": "ok"}


@app.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return Response(content=generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})
