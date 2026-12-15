from typing import Any

import httpx
from sqlalchemy import Engine, inspect
from sqlalchemy.exc import SQLAlchemyError
from typing_extensions import TypedDict

from app.evidence import restricted_columns
from app.prompts import Turn
from app.retriever import Chunk, ClinicalRetriever, SourceType
from app.sql_guard import UnsafeSQLError, validate
from app.sql_tool import SQLResult, SQLTool, TrialDatabase
from app.tracing import Tracing
from common.config import Settings


class TrialColumn(TypedDict):
    name: str
    type: str
    comment: str | None


class TrialTable(TypedDict):
    schema: str
    name: str
    comment: str | None
    columns: list[TrialColumn]


class TrialSQLResult(TypedDict):
    sql: str
    columns: list[str]
    rows: list[list[Any]]


class DocumentSearchResult(TypedDict):
    chunks: list[Chunk]


class ClinicalToolError(Exception):
    """A tool failure with a message suitable for an MCP client."""


def _trial_database(settings: Settings, engine: Engine) -> TrialDatabase:
    return TrialDatabase(
        engine, schema=settings.trial_schema, sample_rows_in_table_info=0, lazy_table_reflection=True,
    )


def _trial_tables(settings: Settings, database: TrialDatabase) -> set[str]:
    return set(settings.trial_tables).intersection(database.get_usable_table_names())


def list_trial_tables(settings: Settings, engine: Engine) -> list[TrialTable]:
    schema = settings.trial_schema
    try:
        database = _trial_database(settings, engine)
        inspector = inspect(engine)
        tables = sorted(_trial_tables(settings, database))
        columns = {table: inspector.get_columns(table, schema=schema) for table in tables}
        hidden = restricted_columns(
            {table: [column["name"] for column in cols] for table, cols in columns.items()},
            settings.evidence_columns,
        )
        return [
            {
                "schema": schema,
                "name": table,
                "comment": inspector.get_table_comment(table, schema=schema).get("text"),
                "columns": [
                    {"name": column["name"], "type": str(column["type"]), "comment": column.get("comment")}
                    for column in columns[table]
                    if column["name"].lower() not in hidden
                ],
            }
            for table in tables
        ]
    except SQLAlchemyError as exc:
        raise ClinicalToolError("The trial schema could not be read.") from exc


def run_trial_sql(sql: str, settings: Settings, engine: Engine) -> TrialSQLResult:
    try:
        database = _trial_database(settings, engine)
        tables = _trial_tables(settings, database)
        inspector = inspect(engine)
        hidden = restricted_columns(
            {
                table: [column["name"] for column in inspector.get_columns(table, schema=settings.trial_schema)]
                for table in tables
            },
            settings.evidence_columns,
        )
        statement = validate(
            sql, settings.trial_schema, settings.sql_row_limit,
            allowed_tables=tables, restricted_columns=hidden,
        )
        columns, rows = database.select(statement)
        return {"sql": statement, "columns": columns, "rows": rows}
    except UnsafeSQLError as exc:
        raise ClinicalToolError("The SQL did not pass read-only validation.") from exc
    except SQLAlchemyError as exc:
        raise ClinicalToolError("The trial database could not execute the query.") from exc


def generate_and_run_sql(sql_tool: SQLTool, question: str, history: list[Turn] | None = None) -> SQLResult:
    return sql_tool.run(question, history or [])


def search_documents(
    retriever: ClinicalRetriever,
    tracing: Tracing,
    query: str,
    source_type: SourceType | None = None,
    k: int | None = None,
) -> list[Chunk]:
    limit = retriever.settings.retriever_top_k
    with tracing.retrieval():
        return retriever.retrieve(query, limit if k is None else min(k, limit), source_type)


async def ask_clinical_agent(
    client: httpx.AsyncClient, question: str, thread_id: str | None = None,
) -> dict[str, Any]:
    payload = {"question": question, "thread_id": thread_id}
    try:
        response = await client.post("ask", json=payload)
        if response.status_code == 409:
            raise ClinicalToolError("A question is already running on this thread.")
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise ClinicalToolError("The clinical RAG API could not process the question.") from exc
