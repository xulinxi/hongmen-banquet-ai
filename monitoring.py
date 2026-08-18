"""Small SQLite monitoring/feedback store used by the Streamlit app."""

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def db_path() -> Path:
    return Path(os.getenv("MONITOR_DB", "data/monitoring.sqlite3"))


def connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS queries (
        id INTEGER PRIMARY KEY, created_at TEXT, question TEXT, role TEXT, act INTEGER,
        method TEXT, provider TEXT, document_ids TEXT, latency_ms REAL,
        spoiler_blocked INTEGER DEFAULT 0, feedback INTEGER
        )"""
    )
    conn.commit()
    return conn


def log_query(question: str, role: str, act: int, method: str, provider: str,
              document_ids: list[str], latency_ms: float, spoiler_blocked: bool) -> int:
    with connect() as conn:
        cursor = conn.execute(
            """INSERT INTO queries
            (created_at, question, role, act, method, provider, document_ids, latency_ms, spoiler_blocked)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (datetime.now(timezone.utc).isoformat(), question, role, act, method, provider,
             json.dumps(document_ids), latency_ms, int(spoiler_blocked)),
        )
        return int(cursor.lastrowid)


def record_feedback(query_id: int, value: int) -> None:
    with connect() as conn:
        conn.execute("UPDATE queries SET feedback = ? WHERE id = ?", (value, query_id))


def rows() -> list[dict]:
    with connect() as conn:
        conn.row_factory = sqlite3.Row
        return [dict(row) for row in conn.execute("SELECT * FROM queries ORDER BY id")]
