"""Versioned, transactional SQLite checkpoint for the paper engine."""
import json
import sqlite3
from pathlib import Path


class PaperStateStore:
    def __init__(self, path: str | Path):
        self.path = str(path)
        with sqlite3.connect(self.path, timeout=5) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS paper_checkpoint (
                    id INTEGER PRIMARY KEY CHECK(id = 1),
                    payload TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS paper_run_intent (
                    id INTEGER PRIMARY KEY CHECK(id = 1),
                    enabled INTEGER NOT NULL CHECK(enabled IN (0, 1))
                )
            """)

    def should_resume(self) -> bool:
        with sqlite3.connect(self.path, timeout=5) as conn:
            row = conn.execute("SELECT enabled FROM paper_run_intent WHERE id=1").fetchone()
        return row is not None and row[0] == 1

    def set_run_intent(self, enabled: bool) -> None:
        with sqlite3.connect(self.path, timeout=5) as conn:
            conn.execute("""
                INSERT INTO paper_run_intent(id, enabled) VALUES(1, ?)
                ON CONFLICT(id) DO UPDATE SET enabled=excluded.enabled
            """, (int(enabled),))

    def load(self) -> dict | None:
        with sqlite3.connect(self.path, timeout=5) as conn:
            row = conn.execute("SELECT payload FROM paper_checkpoint WHERE id=1").fetchone()
        if row is None:
            return None
        payload = json.loads(row[0])
        if payload.get("version") != 1:
            raise ValueError("Unsupported paper checkpoint version")
        return payload

    def save(self, payload: dict) -> None:
        encoded = json.dumps(payload, allow_nan=False, separators=(",", ":"))
        with sqlite3.connect(self.path, timeout=5) as conn:
            conn.execute("""
                INSERT INTO paper_checkpoint(id, payload) VALUES(1, ?)
                ON CONFLICT(id) DO UPDATE SET payload=excluded.payload
            """, (encoded,))
