from collections.abc import Collection

from sqlglot import exp, parse
from sqlglot.errors import ErrorLevel, SqlglotError
from sqlglot.optimizer.normalize_identifiers import normalize_identifiers
from sqlglot.optimizer.scope import Scope, traverse_scope


class UnsafeSQLError(ValueError):
    """The proposed SQL falls outside the read-only trial query policy."""


_DIALECT = "postgres"
_DENIED_FUNCTIONS = {"copy", "pg_sleep", "pg_read_file"}
_DENIED_PREFIXES = ("dblink", "lo_", "pg_read_", "pg_sleep")
_ALLOWED_FUNCTIONS = {
    "abs", "and", "avg", "cast", "case", "ceil", "coalesce", "concat", "count",
    "current_date", "current_timestamp", "date", "date_part", "date_trunc", "dense_rank",
    "exists", "extract", "filter", "floor", "greatest", "if", "lag", "lead", "least",
    "length", "lower", "max", "min", "nullif", "percentile_cont", "percentile_disc",
    "or", "rank", "round", "row_number", "stddev", "stddev_pop", "stddev_samp", "string_agg",
    "group_concat", "substring", "sum", "trim", "upper", "variance", "var_pop", "var_samp",
    # sqlglot normalizes some PostgreSQL built-ins to these internal names.
    "timestamp_trunc", "time_to_str", "time_str_to_time", "ts_or_ds_to_date",
}
_FORBIDDEN_NODES = {"collate", "command", "into", "lock", "operator", "parameter", "placeholder", "tablesample"}
_ALLOWED_CAST_TYPES = {
    "BIGINT", "BOOLEAN", "CHAR", "DATE", "DECIMAL", "DOUBLE", "FLOAT", "INT", "INTERVAL",
    "SMALLINT", "TEXT", "TIME", "TIMETZ", "TIMESTAMP", "TIMESTAMPNTZ", "TIMESTAMPTZ", "VARCHAR",
}


def _validate_tables(
    statement: exp.Select,
    allowed_schema: str,
    allowed_tables: Collection[str] | None,
) -> None:
    cte_references = {
        id(node)
        for scope in traverse_scope(statement)
        for node, source in scope.selected_sources.values()
        if isinstance(node, exp.Table) and isinstance(source, Scope) and not node.db
    }
    for table in statement.find_all(exp.Table):
        if not isinstance(table.this, exp.Identifier) or table.catalog:
            raise UnsafeSQLError("Only named relations are allowed")
        if id(table) in cte_references:
            continue
        if table.db != allowed_schema:
            raise UnsafeSQLError("Physical tables must be explicitly qualified in the trial schema")
        if allowed_tables is not None and table.name not in allowed_tables:
            raise UnsafeSQLError("The query references an unavailable trial table")


def _validate_columns(statement: exp.Select, restricted_columns: Collection[str]) -> None:
    """Reject wildcard projections and any reference to a column outside the evidence allowlist."""
    restricted = {name.lower() for name in restricted_columns}
    for node in statement.walk():
        if isinstance(node, exp.Star) and not isinstance(node.parent, exp.Count):
            raise UnsafeSQLError("Select explicit columns instead of a wildcard")
        if isinstance(node, exp.Column) and node.name.lower() in restricted:
            raise UnsafeSQLError("The query references a column that is not approved for model-visible evidence")


def _clamp_limit(statement: exp.Select, row_limit: int) -> None:
    limit = statement.args.get("limit")
    if limit is None:
        maximum = row_limit
    else:
        options = limit.args.get("limit_options")
        if options and (options.args.get("with_ties") or options.args.get("percent")):
            raise UnsafeSQLError("The row limit cannot use ties or percentages")
        count = limit.args.get("count") if isinstance(limit, exp.Fetch) else limit.expression
        if count is None and isinstance(limit, exp.Fetch):
            maximum = 1  # PostgreSQL defaults FETCH to one row.
        elif isinstance(count, exp.Literal) and count.is_int and int(count.this) >= 0:
            maximum = min(int(count.this), row_limit)
        elif isinstance(count, exp.Null) or (isinstance(count, exp.Column) and count.name == "all"):
            maximum = row_limit
        else:
            raise UnsafeSQLError("LIMIT must be a nonnegative integer")
    statement.set("limit", exp.Limit(expression=exp.Literal.number(maximum)))


def validate(
    sql: str,
    allowed_schema: str,
    row_limit: int,
    *,
    allowed_tables: Collection[str] | None = None,
    restricted_columns: Collection[str] | None = None,
) -> str:
    """Return a bounded PostgreSQL SELECT or reject the proposed query."""
    if row_limit < 1:
        raise ValueError("row_limit must be positive")

    try:
        statements = parse(sql, read=_DIALECT)
        if len(statements) != 1 or not isinstance(statements[0], exp.Select):
            raise UnsafeSQLError("Expected exactly one SELECT statement")
        statement = normalize_identifiers(statements[0], dialect=_DIALECT)
        for node in statement.walk():
            if isinstance(node, (exp.DDL, exp.DML)) and not isinstance(node, exp.Select):
                raise UnsafeSQLError("Only read-only SELECT queries are allowed")
            if node.key in _FORBIDDEN_NODES:
                raise UnsafeSQLError("The query contains an unsupported SQL construct")
            if isinstance(node, exp.DataType) and getattr(node.this, "value", None) not in _ALLOWED_CAST_TYPES:
                raise UnsafeSQLError("The query casts to an unsupported data type")
            if isinstance(node, exp.Func):
                name = (node.name if isinstance(node, exp.Anonymous) else node.sql_name()).lower()
                if (
                    isinstance(node.parent, exp.Dot)
                    or name in _DENIED_FUNCTIONS
                    or name.startswith(_DENIED_PREFIXES)
                    or name not in _ALLOWED_FUNCTIONS
                ):
                    raise UnsafeSQLError("The query uses a function outside the analytical allowlist")

        _validate_tables(statement, allowed_schema, allowed_tables)
        if restricted_columns is not None:
            _validate_columns(statement, restricted_columns)
        _clamp_limit(statement, row_limit)
        return statement.sql(dialect=_DIALECT, comments=False, unsupported_level=ErrorLevel.RAISE)
    except (SqlglotError, RecursionError, OverflowError) as exc:
        raise UnsafeSQLError("The query has unsupported PostgreSQL syntax") from exc
