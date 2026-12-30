import pytest

from rno_mcp.sql_guard import execute_readonly_sql, validate_readonly_sql


def test_allows_simple_select():
    assert validate_readonly_sql("SELECT * FROM flights;") == "SELECT * FROM flights"


@pytest.mark.parametrize(
    "sql",
    [
        "",
        "DELETE FROM flights",
        "PRAGMA table_info(flights)",
        "SELECT 1; DROP TABLE flights",
        "WITH x AS (SELECT 1) DELETE FROM flights",
        "SELECT * FROM flights /* sneaky */; UPDATE flights SET delay_minutes = 0",
    ],
)
def test_blocks_unsafe_sql(sql):
    with pytest.raises(ValueError):
        validate_readonly_sql(sql)


def test_row_cap_truncates():
    result = execute_readonly_sql("SELECT * FROM flights", max_rows=3)
    assert result["row_count"] == 3
    assert result["truncated"] is True
    