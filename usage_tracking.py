"""Persist metadata-only usage records for OpenRouter calls."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from config import LOG_DIR

USAGE_DB_PATH = LOG_DIR / "api_usage.sqlite3"

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS api_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp_utc TEXT NOT NULL,
    source TEXT NOT NULL,
    model TEXT NOT NULL,
    latency_s REAL NOT NULL,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    reported_cost_credits REAL
)
"""

_CREATE_TIMESTAMP_INDEX = """
CREATE INDEX IF NOT EXISTS api_usage_timestamp_idx
ON api_usage (timestamp_utc)
"""


@dataclass(frozen=True)
class UsageRecord:
    timestamp_utc: str
    source: str
    model: str
    latency_s: float
    prompt_tokens: int | None
    completion_tokens: int | None
    reported_cost_credits: float | None


def record_api_usage(
    *,
    source: str,
    model: str,
    latency_s: float,
    prompt_tokens: int | None,
    completion_tokens: int | None,
    cost: float | None,
    db_path: Path = USAGE_DB_PATH,
) -> None:
    """Record usage metadata only; never persist message content or user identity."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path, timeout=30)
    try:
        connection.execute("PRAGMA busy_timeout = 30000")
        connection.execute(_CREATE_TABLE)
        connection.execute(_CREATE_TIMESTAMP_INDEX)
        with connection:
            connection.execute(
                """
                INSERT INTO api_usage (
                    timestamp_utc,
                    source,
                    model,
                    latency_s,
                    prompt_tokens,
                    completion_tokens,
                    reported_cost_credits
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now(timezone.utc).isoformat(),
                    source,
                    model,
                    latency_s,
                    prompt_tokens,
                    completion_tokens,
                    cost,
                ),
            )
    finally:
        connection.close()


def load_usage_records(
    start_utc: datetime,
    end_utc: datetime,
    db_path: Path = USAGE_DB_PATH,
) -> list[UsageRecord]:
    """Load usage records within a timezone-aware UTC interval."""
    if start_utc.tzinfo is None or end_utc.tzinfo is None:
        raise ValueError("Usage report range must use timezone-aware datetimes.")
    if not db_path.exists():
        return []

    start = start_utc.astimezone(timezone.utc).isoformat()
    end = end_utc.astimezone(timezone.utc).isoformat()
    connection = sqlite3.connect(db_path, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA busy_timeout = 30000")
        rows = connection.execute(
            """
            SELECT timestamp_utc, source, model, latency_s, prompt_tokens,
                   completion_tokens, reported_cost_credits
            FROM api_usage
            WHERE timestamp_utc >= ? AND timestamp_utc < ?
            ORDER BY timestamp_utc
            """,
            (start, end),
        ).fetchall()
    finally:
        connection.close()

    return [UsageRecord(**dict(row)) for row in rows]