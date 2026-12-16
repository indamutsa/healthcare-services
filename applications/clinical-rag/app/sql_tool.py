import asyncio
import math
from typing import Any

from langchain_community.utilities import SQLDatabase
from pydantic_ai import Agent
from sqlalchemy import Engine, create_engine, inspect
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from typing_extensions import TypedDict

from app.evidence import restricted_columns
from app.prompts import Turn, question_context
from app.sql_guard import UnsafeSQLError, validate
from app.typed_agents import SQLQuery, run_agent
from common.config import Settings

_DB_CONNECT_TIMEOUT_SECONDS = 5


class SQLResult(TypedDict):
    sql: str | None
    columns: list[str]
    rows: list[list[Any]]
    error: str | None


def create_reader_engine(settings: Settings) -> Engine:
    url = make_url(settings.reader_dsn()).set(
        username=settings.rag_reader_user,
        password=settings.rag_reader_password,
    )
    return create_engine(
        url, pool_pre_ping=True, hide_parameters=True,
        connect_args={"connect_timeout": _DB_CONNECT_TIMEOUT_SECONDS},
    )


def _json_value(value: object) -> object:
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    if isinstance(value, (tuple, list)):
        return [_json_value(element) for element in value]
    if isinstance(value, dict):
        return {key: _json_value(element) for key, element in value.items()}
    return str(value)


class TrialDatabase(SQLDatabase):
    def select(self, statement: str) -> tuple[list[str], list[list[Any]]]:
        # Consume the cursor inside the read-only transaction and preserve column order and types.
        with self._engine.begin() as conn:
            conn.exec_driver_sql("SET TRANSACTION READ ONLY")
            conn.exec_driver_sql("SET LOCAL search_path TO pg_catalog, pg_temp")
            result = conn.exec_driver_sql(statement, execution_options={"no_parameters": True})
            return list(result.keys()), [[_json_value(value) for value in row] for row in result]


def _database_feedback(exc: SQLAlchemyError) -> str:
    if isinstance(exc, DBAPIError):
        diagnostic = getattr(exc.orig, "diag", None)
        if getattr(diagnostic, "message_primary", None):
            return diagnostic.message_primary
    return "The database could not run the query. Verify the referenced tables, columns and types."


class SQLTool:
    def __init__(
        self, settings: Settings, engine: Engine, agent: Agent[None, SQLQuery],
        model_loop: asyncio.AbstractEventLoop,
    ):
        self.settings = settings
        self.engine = engine
        self.agent = agent
        self.model_loop = model_loop

    def run(self, question: str, history: list[Turn]) -> SQLResult:
        result: SQLResult = {"sql": None, "columns": [], "rows": [], "error": None}
        schema = self.settings.trial_schema
        try:
            inspector = inspect(self.engine)
            available_tables = set(inspector.get_table_names(schema=schema))
            tables = sorted(available_tables.intersection(self.settings.trial_tables))
            if not tables:
                return {**result, "error": "No trial tables are available. Run clinical RAG ingestion."}
            database = TrialDatabase(
                self.engine, schema=schema, include_tables=tables, sample_rows_in_table_info=0,
            )
            table_info = database.get_table_info()
            columns = {table: inspector.get_columns(table, schema=schema) for table in tables}
            hidden = restricted_columns(
                {table: [column["name"] for column in cols] for table, cols in columns.items()},
                self.settings.evidence_columns,
            )
            descriptions = {
                table: {
                    "comment": inspector.get_table_comment(table, schema=schema).get("text"),
                    "columns": {
                        column["name"]: column["comment"]
                        for column in columns[table]
                        if column.get("comment") and column["name"].lower() not in hidden
                    },
                }
                for table in tables
            }
        except SQLAlchemyError:
            return {**result, "error": "The trial schema could not be read."}

        feedback = None
        for _ in range(2):
            prompt = question_context(
                question, history, schema=table_info, schema_name=schema, table_descriptions=descriptions,
                row_limit=self.settings.sql_row_limit, previous_database_error=feedback,
                unavailable_columns=sorted(hidden),
            )
            query = run_agent(self.agent, prompt, self.model_loop)
            try:
                statement = validate(
                    query.sql, schema, self.settings.sql_row_limit, allowed_tables=tables,
                    restricted_columns=hidden,
                )
            except UnsafeSQLError:
                return {**result, "error": "The proposed SQL did not pass read-only validation."}

            result["sql"] = statement
            try:
                result["columns"], result["rows"] = database.select(statement)
                return result
            except SQLAlchemyError as exc:
                feedback = _database_feedback(exc)
        return {**result, "error": "The trial database could not execute the query after a retry."}
