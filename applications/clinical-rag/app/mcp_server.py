import asyncio
import logging
from collections.abc import Callable
from contextlib import ExitStack
from hmac import compare_digest
from typing import Annotated, TypeVar

import httpx
import uvicorn
from fastapi import Request
from fastapi.responses import JSONResponse
from mcp.server.fastmcp import FastMCP
from pydantic import Field, StringConstraints, ValidationError
from sqlalchemy.exc import SQLAlchemyError
from starlette.types import ASGIApp, Receive, Scope, Send

from app import mcp_tools
from app.api import AskQuestion, AskResponse, AskThreadID
from app.prompts import Turn
from app.retriever import ClinicalRetriever, SourceType
from app.sql_tool import SQLResult, SQLTool, create_reader_engine
from app.tracing import configure_tracing
from app.typed_agents import build_agents
from common.config import get_settings

logger = logging.getLogger(__name__)
Result = TypeVar("Result")
NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class MCPAuthorization:
    def __init__(self, app: ASGIApp, token: str | None):
        self.app = app
        self.token = token.encode() if token else None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] == "/health":
            await self.app(scope, receive, send)
            return

        headers = Request(scope).headers
        authorization = headers.getlist("authorization")
        scheme, _, token = authorization[0].partition(" ") if len(authorization) == 1 else ("", "", "")
        if self.token is None or scheme.lower() != "bearer" or not compare_digest(self.token, token.encode()):
            response = JSONResponse(
                {"detail": "Valid bearer authentication is required."}, status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
        elif "origin" in headers:
            response = JSONResponse({"detail": "Browser origins are not allowed."}, status_code=403)
        else:
            await self.app(scope, receive, send)
            return
        await response(scope, receive, send)


async def _run_tool(function: Callable[..., Result], *args: object) -> Result:
    try:
        return await asyncio.to_thread(function, *args)
    except mcp_tools.ClinicalToolError:
        raise
    except Exception as exc:
        logger.warning("Clinical MCP tool %s failed (%s)", function.__name__, type(exc).__name__)
        raise mcp_tools.ClinicalToolError("The clinical tool is unavailable.") from None


_API_PRINCIPAL_LABEL = "mcp"


async def serve() -> None:
    settings = get_settings()
    if not settings.rag_api_token:
        raise ValueError("RAG_API_TOKEN must be set so the MCP server can call /ask")
    with ExitStack() as stack:
        engine = create_reader_engine(settings)
        stack.callback(engine.dispose)
        tracing = stack.enter_context(configure_tracing(settings))
        _, sql_writer = build_agents(settings)
        sql_tool = SQLTool(settings, engine, sql_writer, asyncio.get_running_loop())
        retriever = ClinicalRetriever(settings, engine.url)

        server = FastMCP(
            "clinical-rag", host=settings.mcp_bind_host, port=settings.mcp_port,
            stateless_http=True, json_response=True, streamable_http_path="/mcp",
        )

        @server.tool()
        async def list_trial_tables() -> list[mcp_tools.TrialTable]:
            """List available trial tables, column types, and comments before writing SQL."""
            return await _run_tool(mcp_tools.list_trial_tables, settings, engine)

        @server.tool()
        async def run_trial_sql(sql: NonEmptyText) -> mcp_tools.TrialSQLResult:
            """Run one read-only SELECT on schema-qualified trial tables and return the bounded SQL, columns, and rows."""
            return await _run_tool(mcp_tools.run_trial_sql, sql, settings, engine)

        @server.tool()
        async def generate_and_run_sql(question: AskQuestion, history: list[Turn] | None = None) -> SQLResult:
            """Generate and run read-only SQL. Supply earlier question and answer pairs for follow-ups."""
            return await _run_tool(mcp_tools.generate_and_run_sql, sql_tool, question, history)

        @server.tool()
        async def search_documents(
            query: NonEmptyText,
            source_type: SourceType | None = None,
            k: Annotated[int, Field(gt=0)] | None = None,
        ) -> mcp_tools.DocumentSearchResult:
            """Find trial protocol sections or patient visit records. Filter by source type or request fewer matches."""
            chunks = await _run_tool(mcp_tools.search_documents, retriever, tracing, query, source_type, k)
            return {"chunks": chunks}

        async with httpx.AsyncClient(
            base_url=settings.clinical_rag_api_url.rstrip("/") + "/",
            timeout=settings.clinical_rag_api_timeout_seconds,
            trust_env=False,
            headers={"Authorization": f"Bearer {settings.rag_api_token}", "X-User": _API_PRINCIPAL_LABEL},
        ) as api_client:

            @server.tool()
            async def ask_clinical_agent(question: AskQuestion, thread_id: AskThreadID | None = None) -> AskResponse:
                """Ask the full clinical agent for a cited answer. Reuse its returned thread ID for a follow-up."""
                result = await mcp_tools.ask_clinical_agent(api_client, question, thread_id)
                try:
                    return AskResponse.model_validate(result)
                except ValidationError:
                    raise mcp_tools.ClinicalToolError("The clinical RAG API returned an invalid answer.") from None

            @server.custom_route("/health", methods=["GET"])
            async def health(_: Request) -> JSONResponse:
                def check_database() -> None:
                    with engine.connect() as conn:
                        conn.exec_driver_sql("SELECT 1")

                try:
                    await asyncio.to_thread(check_database)
                except SQLAlchemyError:
                    return JSONResponse({"status": "unavailable"}, status_code=503)
                return JSONResponse({"status": "ok"})

            application = MCPAuthorization(server.streamable_http_app(), settings.mcp_auth_token)
            await uvicorn.Server(uvicorn.Config(
                application, host=settings.mcp_bind_host, port=settings.mcp_port,
            )).serve()


if __name__ == "__main__":
    asyncio.run(serve())
