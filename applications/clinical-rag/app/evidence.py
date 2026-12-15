"""Model-visible evidence policy: only allowlisted columns may reach the model provider."""
from collections.abc import Collection, Mapping


def restricted_columns(columns_by_table: Mapping[str, Collection[str]], allowed: Collection[str]) -> set[str]:
    """Return every reflected column name that is not on the evidence allowlist."""
    permitted = {name.lower() for name in allowed}
    return {
        column.lower()
        for columns in columns_by_table.values()
        for column in columns
        if column.lower() not in permitted
    }
