from __future__ import annotations

import json
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any


class JsonCache:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialise()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.execute("PRAGMA journal_mode=WAL")
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialise(self) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS analysis_cache (
                    cache_key TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    expires_at REAL NOT NULL
                )
                """
            )

    def get(self, key: str) -> dict[str, Any] | None:
        now = time.time()
        with self._connection() as connection:
            row = connection.execute(
                "SELECT payload FROM analysis_cache WHERE cache_key = ? AND expires_at > ?",
                (key, now),
            ).fetchone()
        if row is None:
            return None
        payload = json.loads(row[0])
        payload["cache_hit"] = True
        return payload

    def put(self, key: str, payload: dict[str, Any], *, ttl_seconds: int = 900) -> None:
        now = time.time()
        serialised = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO analysis_cache(cache_key, payload, created_at, expires_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                    payload = excluded.payload,
                    created_at = excluded.created_at,
                    expires_at = excluded.expires_at
                """,
                (key, serialised, now, now + ttl_seconds),
            )

    def clear(self) -> None:
        with self._connection() as connection:
            connection.execute("DELETE FROM analysis_cache")
