from __future__ import annotations

import sqlite3
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "data" /"rno_ops.db"

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS gates (
    gate_id TEXT PRIMARY KEY,
    concourse TEXT NOT NULL CHECK (concourse IN ('B', 'C')),
    status TEXT NOT NULL CHECK (status IN ('OPEN', 'OCCUPIED', 'MAINTENANCE')),
    aircraft_size TEXT NOT NULL CHECK (aircraft_size IN ('NARROWBODY', 'REGIONAL'))
);

CREATE TABLE IF NOT EXISTS flights (
    flight_id TEXT PRIMARY KEY,
    airline TEXT NOT NULL,
    direction TEXT NOT NULL CHECK (direction IN ('ARRIVAL', 'DEPARTURE')),
    origin_or_dest TEXT NOT NULL,
    scheduled_time TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ON_TIME', 'DELAYED', 'BOARDING', 'CANCELLED')),
    delay_minutes INTEGER NOT NULL DEFAULT 0 CHECK (delay_minutes >= 0),
    delay_reason TEXT NOT NULL CHECK (delay_reason IN ('WEATHER', 'DEICING', 'CREW', 'ATC', 'NONE')),
    gate_id TEXT NOT NULL REFERENCES gates(gate_id)
);

CREATE TABLE IF NOT EXISTS weather_obs (
    obs_time TEXT PRIMARY KEY,
    temp_f INTEGER NOT NULL,
    wind_kts INTEGER NOT NULL,
    snow_inches REAL NOT NULL,
    visibility_mi REAL NOT NULL,
    deicing_active INTEGER NOT NULL CHECK (deicing_active IN (0, 1)),
    conditions TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS gate_proposals (
    proposal_id TEXT PRIMARY KEY,
    flight_id TEXT NOT NULL REFERENCES flights(flight_id),
    from_gate TEXT NOT NULL REFERENCES gates(gate_id),
    to_gate TEXT NOT NULL REFERENCES gates(gate_id),
    reason TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED')),
    created_at TEXT NOT NULL,
    decided_at TEXT,
    decided_by TEXT
);
"""

SEED_GATES = [
    ("B1", "B", "OCCUPIED", "NARROWBODY"),
    ("B2", "B", "OCCUPIED", "NARROWBODY"),
    ("B3", "B", "OPEN", "NARROWBODY"),
    ("B4", "B", "MAINTENANCE", "REGIONAL"),
    ("C1", "C", "OCCUPIED", "NARROWBODY"),
    ("C2", "C", "OCCUPIED", "REGIONAL"),
    ("C3", "C", "OPEN", "NARROWBODY"),
    ("C4", "C", "OCCUPIED", "NARROWBODY"),
]

SEED_FLGHTS = [
    ("WN1420", "Southwest", "DEPARTURE", "LAS", "2026-02-13T08:15:00-08:00", "DELAYED", 45, "DEICING", "B1"),
    ("WN2208", "Southwest", "ARRIVAL", "DEN", "2026-02-13T08:40:00-08:00", "DELAYED", 35, "WEATHER", "B2"),
    ("UA512", "United", "DEPARTURE", "SFO", "2026-02-13T08:30:00-08:00", "DELAYED", 50, "DEICING", "C1"),
    ("UA1890", "United", "ARRIVAL", "DEN", "2026-02-13T09:10:00-08:00", "ON_TIME", 0, "NONE", "C3"),
    ("AS3314", "Alaska", "DEPARTURE", "SEA", "2026-02-13T08:25:00-08:00", "BOARDING", 15, "DEICING", "C2"),
    ("DL1104", "Delta", "ARRIVAL", "SLC", "2026-02-13T09:05:00-08:00", "ON_TIME", 0, "NONE", "B3"),
    ("AA2741", "American", "DEPARTURE", "PHX", "2026-02-13T08:50:00-08:00", "DELAYED", 25, "CREW", "C4"),
    ("WN904", "Southwest", "DEPARTURE", "OAK", "2026-02-13T09:30:00-08:00", "CANCELLED", 0, "WEATHER", "B4"),
]

SEED_WEATHER = [
    ("2026-02-13T06:00:00-08:00", 29, 12, 0.4, 3.0, 1, "Light Snow"),
    ("2026-02-13T07:00:00-08:00", 27, 16, 1.2, 1.5, 1, "Moderate Snow"),
    ("2026-02-13T08:00:00-08:00", 26, 18, 2.1, 0.75, 1, "Heavy Snow / De-icing Active"),
    ("2026-02-13T09:00:00-08:00", 28, 14, 0.6, 2.5, 1, "Light Snow Tapering"),
]

SEED_PROPOSALS = [
    (
      "PROP-0001",
        "WN1420",
        "B1",
        "B3",
        "B1 de-icing truck congestion; B3 is open and narrowbody-capable.",
        "PENDING",
        "2026-02-13T08:05:00-08:00",
        None,
        None, 
    ),
]

def get_rw_connection(db_path: Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def get_readonly_connection(db_path: Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    uri = f"file:{Path(db_path).resolve()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn

def init_db(db_path: Path = DEFAULT_DB_PATH, reset: bool = False) -> dict[str, int]:
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if reset and db_path.exists():
        db_path.unlink()

    with get_rw_connection(db_path) as conn:
        conn.executescript(SCHEMA_SQL)
        count = conn.execute("SELECT COUNT(*) FROM gates").fetchone()[0]
        if count == 0:
            conn.executemany("INSERT INTO gates VALUES (?, ?, ?, ?)", SEED_GATES)
            conn.executemany("INSERT INTO flights VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", SEED_FLGHTS)
            conn.executemany("INSERT INTO weather_obs VALUES (?, ?, ?, ?, ?, ?, ?)", SEED_WEATHER)
            conn.executemany("INSERT INTO gate_proposals VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", SEED_PROPOSALS)
            conn.commit()

        return {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("gates", "flights", "weather_obs", "gate_proposals")
        }

if __name__ == "__main__":
    counts = init_db()
    print(f"Seeded {DEFAULT_DB_PATH}: {counts}")