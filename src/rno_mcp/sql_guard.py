from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from rno_mcp.db import DEFAULT_DB_PATH, get_readonly_connection

MAX_ROWS = 50

FORBIDDEN_KEYWORDS = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "CREATE",
    "REPLACE",
    "TRUNCATE",
    "ATTACH",
    "DETACH",
    "PRAGMA",
    "VACUUM",
    "REINDEX",
}

_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", flags=re.DOTALL)
_LINE_COMMENT_RE = re.compile(r"--[^\n]*")
_FORBIDDEN_RE = re.compile(
    r"\b(" + "|".join(sorted(FORBIDDEN_KEYWORDS)) + r")\b",
    flags=re.IGNORECASE,
)


def validate_readonly_sql(sql: str) -> str:
    """Validate that a SQL string is a single read-only SELECT/WITH query."""
    if not sql or not sql.strip():
        raise ValueError("SQL query must not be empty.")

    cleaned = _BLOCK_COMMENT_RE.sub(" ", sql)
    cleaned = _LINE_COMMENT_RE.sub(" ", cleaned).strip()

    if cleaned.endswith(";"):
        cleaned = cleaned[:-1].strip()

    if ";" in cleaned:
        raise ValueError("Multiple SQL statements are not allowed.")

    first_token = cleaned.split(maxsplit=1)[0].upper() if cleaned else ""
    if first_token not in {"SELECT", "WITH"}:
        raise ValueError("Only SELECT (or read-only WITH ... SELECT) queries are allowed.")

    match = _FORBIDDEN_RE.search(cleaned)
    if match:
        raise ValueError(f"Forbidden SQL keyword detected: {match.group(1).upper()}")

    return cleaned


def execute_readonly_sql(
    sql: str,
    max_rows: int = 25,
    db_path: Path = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    """Validate and run a bounded read-only SQL query using SQLite mode=ro."""
    cleaned_sql = validate_readonly_sql(sql)
    safe_limit = max(1, min(int(max_rows), MAX_ROWS))

    with get_readonly_connection(db_path) as conn:
        cursor = conn.execute(cleaned_sql)
        columns = [col[0] for col in (cursor.description or [])]
        fetched = cursor.fetchmany(safe_limit + 1)

    truncated = len(fetched) > safe_limit
    rows = [dict(row) for row in fetched[:safe_limit]]
    return {
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
        "truncated": truncated,
    }