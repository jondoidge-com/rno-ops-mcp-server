from __future__ import annotations

import json
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TypeVar

DEFAULT_AUDIT_LOG = Path(__file__).resolve().parents[2] / "data" / "audit.jsonl"

T = TypeVar("T")

def record_audit(
        tool: str,
        args: dict[str, Any],
        outcome: str,
        duration_ms: float,
        row_count: int | None = None,
        error: str | None = None,
        log_path: Path = DEFAULT_AUDIT_LOG,
) -> dict[str, Any]: 
    """Append one structured JSONL audit event to disk."""
    entry: dict[str, Any] = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "tool": tool,
        "args": args,
        "outcome": outcome,
        "duration_ms": round(duration_ms, 2),
        "row_count": row_count,
        "error": error,
    }
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")
    return entry


def _extract_row_count(result: Any) -> int | None:
    if isinstance(result, list):
        return len(result)
    if isinstance(result, dict) and isinstance(result.get("row_count"), int):
        return result["row_count"]
    return None


def run_audited(
        tool: str,
        args: dict[str, Any],
        fn: Callable[[], T],
        log_path: Path = DEFAULT_AUDIT_LOG,
) -> T:
    """Execute a tool function, measure latency, and log success or error."""
    start = time.perf_counter()
    try:
        result = fn()
    except Exception as exc:
        duration_ms = (time.perf_counter() - start) * 1000
        record_audit(
            tool=tool,
            args=args,
            outcome="error",
            duration_ms=duration_ms,
            error=f"{type(exc).__name__}: {exc}",
            log_path=log_path,
        )
        raise
    else:
        duration_ms = (time.perf_counter() - start) * 1000
        record_audit(
            tool=tool,
            args=args,
            outcome="ok",
            duration_ms=duration_ms,
            row_count=_extract_row_count(result),
            log_path=log_path,
        )
        return result