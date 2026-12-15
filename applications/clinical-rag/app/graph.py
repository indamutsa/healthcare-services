import asyncio
import logging
from collections.abc import Iterator
from datetime import timedelta
from functools import partial
from typing import Any

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from pydantic import TypeAdapter
from pydantic_ai import Agent
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from typing_extensions import TypedDict

from app.mcp_tools import ClinicalToolError, DocumentSearchResult, generate_and_run_sql, search_documents
from app.prompts import ANSWER_PROMPT, Turn, question_context
from app.retriever import Chunk, ClinicalRetriever
from app.sql_tool import SQLResult, SQLTool
from app.tracing import Tracing
from app.typed_agents import Route, RouteDecision, SQLQuery, run_agent
from common.config import Settings

logger = logging.getLogger(__name__)

_HISTORY_TURNS = 8
_SQL_TOOL_NAME = "generate_and_run_sql"
_DOCS_TOOL_NAME = "search_documents"
_SQL_RESULT = TypeAdapter(SQLResult)
_DOCS_RESULT = TypeAdapter(DocumentSearchResult)


class Source(TypedDict):
    citation: str
    metadata: dict[str, Any]
    score: float | None


class AgentState(TypedDict, total=False):
    question: str
    route: Route
    sql_result: SQLResult | None
    chunks: list[Chunk]
    docs_error: str | None
    answer: str
    sources: list[Source]
    history: list[Turn]


def _citation(chunk: Chunk) -> str | None:
    metadata = chunk["metadata"]
    if metadata.get("source_type") == "protocol" and metadata.get("nct_id") and metadata.get("section"):
        return f"[{metadata['nct_id']} §{metadata['section']}]"
    if metadata.get("source_type") == "record" and metadata.get("record_id"):
        return f"[{metadata['record_id']}]"
    return None


def cited_chunks(chunks: list[Chunk]) -> Iterator[tuple[str, Chunk]]:
    for chunk in chunks:
        citation = _citation(chunk)
        if citation:
            yield citation, chunk


async def _load_mcp_tools(url: str, settings: Settings) -> tuple[BaseTool, BaseTool]:
    if not settings.mcp_auth_token:
        raise ValueError("MCP_AUTH_TOKEN must be set when MCP_SERVER_URL is configured")
    timeout = timedelta(seconds=settings.mcp_timeout_seconds)
    client = MultiServerMCPClient({
        "clinical": {
            "transport": "streamable_http",
            "url": url,
            "headers": {"Authorization": f"Bearer {settings.mcp_auth_token}"},
            "timeout": timeout,
            "sse_read_timeout": timeout,
        },
    })
    tools = {tool.name: tool for tool in await client.get_tools()}
    if _SQL_TOOL_NAME not in tools or _DOCS_TOOL_NAME not in tools:
        raise RuntimeError("The clinical MCP server did not advertise the required SQL and document tools")
    return tools[_SQL_TOOL_NAME], tools[_DOCS_TOOL_NAME]


def _call_mcp_tool(
    tool: BaseTool, arguments: dict[str, Any], loop: asyncio.AbstractEventLoop, tracing: Tracing,
) -> str:
    with tracing.mcp_tool(tool.name):
        content = asyncio.run_coroutine_threadsafe(tool.ainvoke(arguments), loop).result()
    # MCP dictionary results are also available as JSON text in the adapter's tool content.
    if isinstance(content, list) and len(content) == 1:
        content = content[0]
    if isinstance(content, dict) and content.get("type") == "text":
        content = content.get("text")
    if not isinstance(content, str):
        raise ValueError("The clinical MCP tool did not return JSON text")
    return content


async def build_graph(
    settings: Settings,
    checkpointer: PostgresSaver,
    reader_engine: Engine,
    tracing: Tracing,
    router: Agent[None, RouteDecision],
    sql_writer: Agent[None, SQLQuery],
) -> CompiledStateGraph:
    model_loop = asyncio.get_running_loop()
    if mcp_url := settings.mcp_server_url:
        sql_tool, docs_tool = await _load_mcp_tools(mcp_url, settings)

        def run_sql(question: str, history: list[Turn]) -> SQLResult:
            arguments = {"question": question, "history": history}
            try:
                content = _call_mcp_tool(sql_tool, arguments, model_loop, tracing)
                return _SQL_RESULT.validate_json(content)
            except Exception as exc:
                logger.warning("Clinical MCP SQL request failed (%s)", type(exc).__name__)
                return {"sql": None, "rows": [], "columns": [], "error": "The SQL tool is unavailable."}

        def retrieve(query: str) -> list[Chunk]:
            try:
                content = _call_mcp_tool(docs_tool, {"query": query}, model_loop, tracing)
                return _DOCS_RESULT.validate_json(content)["chunks"]
            except Exception as exc:
                logger.warning("Clinical MCP retrieval failed (%s)", type(exc).__name__)
                raise ClinicalToolError("The document tool is unavailable.") from exc

    else:
        logger.info("MCP_SERVER_URL is unset. Using local clinical tools.")
        local_sql = SQLTool(settings, reader_engine, sql_writer, model_loop)
        retriever = ClinicalRetriever(settings, reader_engine.url)
        run_sql = partial(generate_and_run_sql, local_sql)
        retrieve = partial(search_documents, retriever, tracing)

    answer_model = ChatOpenAI(
        base_url=settings.litellm_api_base(),
        api_key=settings.litellm_master_key,
        model=settings.llm_model_alias,
        max_retries=0,
    )

    def route(state: AgentState) -> AgentState:
        prompt = question_context(state["question"], state.get("history", []))
        decision = run_agent(router, prompt, model_loop)
        return {"route": decision.route, "sql_result": None, "chunks": [], "docs_error": None}

    def sql(state: AgentState) -> AgentState:
        return {"sql_result": run_sql(state["question"], state.get("history", []))}

    def docs(state: AgentState) -> AgentState:
        history = state.get("history", [])
        query = state["question"]
        if history:
            query = f"{query}\nPrevious question for context: {history[-1]['question']}"
        try:
            return {"chunks": retrieve(query)}
        except (ClinicalToolError, SQLAlchemyError):
            return {"docs_error": "The document index is unavailable."}

    def answer(state: AgentState, config: RunnableConfig) -> AgentState:
        history = state.get("history", [])
        result = state["sql_result"]
        sources: dict[str, Source] = {}
        passages = []
        for citation, chunk in cited_chunks(state["chunks"]):
            sources.setdefault(citation, {
                "citation": citation, "metadata": chunk["metadata"], "score": chunk["score"],
            })
            passages.append({"citation": citation, "text": chunk["text"]})

        if passages or (result and result["rows"]):
            message = answer_model.invoke(
                [
                    ("system", ANSWER_PROMPT),
                    ("human", question_context(
                        state["question"], history, sql_result=result, passages=passages,
                        document_error=state.get("docs_error"),
                    )),
                ],
                config=config,
            )
            response = message.text().strip()
        else:
            errors = [error for error in (result and result["error"], state.get("docs_error")) if error]
            response = " ".join(errors) or "The available data does not contain an answer."

        if not response:
            response = "The available data does not contain an answer."
        if result and result["sql"]:
            label = "SQL attempted" if result["error"] else "SQL used"
            response = f"{response}\n\n{label}\n\n```sql\n{result['sql']}\n```"
        return {
            "answer": response,
            "sources": list(sources.values()),
            "history": [*history, {"question": state["question"], "answer": response}][-_HISTORY_TURNS:],
        }

    graph = StateGraph(AgentState)
    graph.add_node("route_question", route)
    graph.add_node("sql", sql)
    graph.add_node("docs", docs)
    graph.add_node("compose_answer", answer)
    graph.add_edge(START, "route_question")
    graph.add_conditional_edges(
        "route_question", lambda state: state["route"], {"sql": "sql", "docs": "docs", "both": "sql"},
    )
    graph.add_conditional_edges(
        "sql", lambda state: state["route"] == "both", {True: "docs", False: "compose_answer"},
    )
    graph.add_edge("docs", "compose_answer")
    graph.add_edge("compose_answer", END)
    return graph.compile(checkpointer=checkpointer)
