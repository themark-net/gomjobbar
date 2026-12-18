"""SQLite-backed Experience Journal (raw JSON KV store).

Matches the exact test contract:
    db = ExperienceJournalDB(':memory:')
    db.insert_or_update("test_user", {"skills": ["Python"], "experiences": []})
    retrieved = db.get("test_user")
See Decision 0002 (raw storage) and Decision 0007.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, NoReturn, Optional

from .config import CONFIG, logger


class ExperienceJournalDB:
    """Lightweight KV store for user experience journals (JSON blobs)."""

    def __init__(self, db_path: str | None = None):
        self.db_path = db_path or CONFIG["db_path"]
        self._is_memory = self.db_path == ":memory:"
        if self._is_memory:
            self._conn = sqlite3.connect(":memory:", check_same_thread=False)
        else:
            self._ensure_parent()
        self._ensure_schema()

    def _ensure_parent(self) -> None:
        """Create the journal directory. An unwritable folder fails with a recovery hint."""
        parent = Path(self.db_path).expanduser().parent
        try:
            parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise OSError(
                f"FAIL: cannot create journal directory {parent}. "
                "Recovery: set GOMJOBBAR_DATA_DIR or JOURNAL_DB_PATH to a writable folder."
            ) from exc

    def _raise_db(self, exc: BaseException) -> NoReturn:
        raise sqlite3.OperationalError(
            f"FAIL: journal database at {self.db_path} cannot be used ({exc}). "
            "Recovery: move or back up the database if it is corrupt, or set "
            "GOMJOBBAR_DATA_DIR or JOURNAL_DB_PATH to a fresh writable folder."
        ) from exc

    def _connect(self):
        if self._is_memory:
            return self._conn
        try:
            return sqlite3.connect(self.db_path, check_same_thread=False)
        except sqlite3.Error as exc:
            self._raise_db(exc)

    def _ensure_schema(self):
        conn = self._connect()
        try:
            try:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS journals (
                        user_key TEXT PRIMARY KEY,
                        data TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    )
                    """
                )
                conn.commit()
            except sqlite3.Error as exc:
                self._raise_db(exc)
        finally:
            if not self._is_memory:
                conn.close()

    def insert_or_update(self, user_key: str, data: Dict[str, Any]) -> None:
        """Store or replace the journal for user_key. Stores raw payload (test expects round-trip of input shape)."""
        payload = json.dumps(data, default=str)
        now = datetime.now(timezone.utc).isoformat()
        conn = self._connect()
        try:
            try:
                conn.execute(
                    """
                    INSERT INTO journals (user_key, data, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(user_key) DO UPDATE SET
                        data = excluded.data,
                        updated_at = excluded.updated_at
                    """,
                    (user_key, payload, now),
                )
                conn.commit()
            except sqlite3.Error as exc:
                self._raise_db(exc)
        finally:
            if not self._is_memory:
                conn.close()
        logger.debug("journal upserted", user_key=user_key)

    def get(self, user_key: str) -> Optional[Dict[str, Any]]:
        conn = self._connect()
        try:
            try:
                row = conn.execute(
                    "SELECT data FROM journals WHERE user_key = ?", (user_key,)
                ).fetchone()
            except sqlite3.Error as exc:
                self._raise_db(exc)
        finally:
            if not self._is_memory:
                conn.close()
        if row:
            try:
                return json.loads(row[0])
            except json.JSONDecodeError as exc:
                raise ValueError(
                    "FAIL: a journal row is not valid JSON. "
                    "Recovery: back up the database and replace that row with valid JSON, "
                    "then run the command again."
                ) from exc
        return None

    def list_user_keys(self) -> list[str]:
        """Return journal user_keys (Decision 0022 operator-user pick)."""
        conn = self._connect()
        try:
            try:
                rows = conn.execute("SELECT user_key FROM journals ORDER BY updated_at DESC").fetchall()
            except sqlite3.Error as exc:
                self._raise_db(exc)
        finally:
            if not self._is_memory:
                conn.close()
        return [str(r[0]) for r in rows]

    def delete(self, user_key: str) -> None:
        conn = self._connect()
        try:
            try:
                conn.execute("DELETE FROM journals WHERE user_key = ?", (user_key,))
                conn.commit()
            except sqlite3.Error as exc:
                self._raise_db(exc)
        finally:
            if not self._is_memory:
                conn.close()

    @contextmanager
    def session(self):
        """Context manager for batch operations (future use)."""
        conn = self._connect()
        try:
            yield conn
        finally:
            if not self._is_memory:
                conn.close()
