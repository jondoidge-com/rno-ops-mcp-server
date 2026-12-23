from __future__ import annotations

from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from rno_mcp.db import DEFAULT_DB_PATH, get_readonly_connection, init_db

PLAYBOOKS_DIR = Path(__file__).resolve().parents[2] / "data" / "playbooks"
VALID_FLIGHT_STATUSES = {"ON_TIME", "DELAYED", "BOARDING", "CANCELLED"}
VALID_CONCOURSES = {"B", "C"}

mcp = MCPServer("rno-ops-mcp-server", version="0.1.0")


@mcp.tool()
def list_flights(
    status: str | None = None,
    airline: str | None = None,
) -> list[dict[str, Any]]:
    """List RNO flights, optionally filtered by status or airline name."""
    clauses: list[str] = []
    params: list[Any] = []

    if status is not None:
        normalized = status.strip().upper()
        if normalized not in VALID_FLIGHT_STATUSES:
            raise ValueError(
                f"Invalid status '{status}'. Must be one of: {sorted(VALID_FLIGHT_STATUSES)}"
            )
        clauses.append("status = ?")
        params.append(normalized)

    if airline is not None:
        clauses.append("LOWER(airline) = LOWER(?)")
        params.append(airline.strip())

    sql = "SELECT * FROM flights"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY scheduled_time ASC"

    with get_readonly_connection(DEFAULT_DB_PATH) as conn:
        rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]


@mcp.tool()
def get_gate_status(concourse: str | None = None) -> list[dict[str, Any]]:
    """Return RNO gates, their operational status, aircraft size, and assigned flight count."""
    sql = """
        SELECT
            g.gate_id,
            g.concourse,
            g.status,
            g.aircraft_size,
            COUNT(f.flight_id) AS assigned_flights
        FROM gates g
        LEFT JOIN flights f ON f.gate_id = g.gate_id
    """
    params: list[Any] = []

    if concourse is not None:
        normalized = concourse.strip().upper()
        if normalized not in VALID_CONCOURSES:
            raise ValueError(
                f"Invalid concourse '{concourse}'. Must be one of: {sorted(VALID_CONCOURSES)}"
            )
        sql += " WHERE g.concourse = ?"
        params.append(normalized)

    sql += " GROUP BY g.gate_id ORDER BY g.gate_id ASC"

    with get_readonly_connection(DEFAULT_DB_PATH) as conn:
        rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]


@mcp.tool()
def get_weather_brief(limit: int = 4) -> list[dict[str, Any]]:
    """Return the most recent KRNO weather and de-icing observations (1 to 24)."""
    safe_limit = max(1, min(int(limit), 24))

    with get_readonly_connection(DEFAULT_DB_PATH) as conn:
        rows = conn.execute(
            "SELECT * FROM weather_obs ORDER BY obs_time DESC LIMIT ?",
            (safe_limit,),
        ).fetchall()
        return [dict(row) for row in rows]


@mcp.resource("rno://playbooks/winter-deicing")
def winter_deicing_playbook() -> str:
    """RNO Winter De-Icing & Snow Operations Playbook."""
    return (PLAYBOOKS_DIR / "winter_deicing.md").read_text(encoding="utf-8")


@mcp.resource("rno://playbooks/gate-reassignment")
def gate_reassignment_playbook() -> str:
    """RNO Gate Reassignment Standard Operating Procedure."""
    return (PLAYBOOKS_DIR / "gate_reassignment.md").read_text(encoding="utf-8")


def main() -> None:
    init_db(DEFAULT_DB_PATH)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()