"""Pluggable key-value storage backends without ORM dependencies."""

import sqlite3
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from threading import RLock
from typing import cast

from app.persistence.exceptions import StorageError


@dataclass(frozen=True, slots=True)
class StorageEntry:
    namespace: str
    key: str
    payload: str
    created_at: datetime
    updated_at: datetime
    expires_at: datetime | None


class Storage(ABC):
    """Minimal replaceable storage contract consumed by repositories."""

    @abstractmethod
    def put(
        self,
        namespace: str,
        key: str,
        payload: str,
        *,
        expires_at: datetime | None = None,
    ) -> StorageEntry:
        """Atomically insert or replace one namespaced record."""

    @abstractmethod
    def get(self, namespace: str, key: str) -> StorageEntry | None:
        """Return one record without interpreting its payload."""

    @abstractmethod
    def delete(self, namespace: str, key: str) -> bool:
        """Delete one record and report whether it existed."""

    @abstractmethod
    def list(self, namespace: str) -> tuple[StorageEntry, ...]:
        """List a namespace in deterministic key order."""

    @abstractmethod
    def close(self) -> None:
        """Release backend resources idempotently."""

    @abstractmethod
    def health_check(self) -> bool:
        """Return whether the storage backend can serve requests."""


class InMemoryStorage(Storage):
    """Thread-safe transient storage with the same semantics as SQLite."""

    def __init__(self) -> None:
        self._entries: dict[tuple[str, str], StorageEntry] = {}
        self._lock = RLock()

    def put(
        self,
        namespace: str,
        key: str,
        payload: str,
        *,
        expires_at: datetime | None = None,
    ) -> StorageEntry:
        now = datetime.now(UTC)
        with self._lock:
            existing = self._entries.get((namespace, key))
            entry = StorageEntry(
                namespace=namespace,
                key=key,
                payload=payload,
                created_at=existing.created_at if existing else now,
                updated_at=now,
                expires_at=expires_at,
            )
            self._entries[(namespace, key)] = entry
            return entry

    def get(self, namespace: str, key: str) -> StorageEntry | None:
        with self._lock:
            return self._entries.get((namespace, key))

    def delete(self, namespace: str, key: str) -> bool:
        with self._lock:
            return self._entries.pop((namespace, key), None) is not None

    def list(self, namespace: str) -> tuple[StorageEntry, ...]:
        with self._lock:
            return tuple(
                self._entries[(namespace, key)]
                for item_namespace, key in sorted(self._entries)
                if item_namespace == namespace
            )

    def close(self) -> None:
        with self._lock:
            self._entries.clear()

    def health_check(self) -> bool:
        return True


class SQLiteStorage(Storage):
    """Durable SQLite key-value storage using atomic SQL upserts."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(
            self.path,
            check_same_thread=False,
            timeout=30.0,
        )
        self._connection.execute("PRAGMA journal_mode = WAL")
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.execute("PRAGMA busy_timeout = 30000")
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS persistence_records (
                namespace TEXT NOT NULL,
                record_key TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                expires_at TEXT,
                PRIMARY KEY (namespace, record_key)
            )
            """
        )
        self._connection.commit()
        self._lock = RLock()
        self._closed = False

    def put(
        self,
        namespace: str,
        key: str,
        payload: str,
        *,
        expires_at: datetime | None = None,
    ) -> StorageEntry:
        now = datetime.now(UTC)
        with self._lock:
            self._ensure_open()
            self._connection.execute(
                """
                INSERT INTO persistence_records
                    (namespace, record_key, payload, created_at, updated_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(namespace, record_key) DO UPDATE SET
                    payload = excluded.payload,
                    updated_at = excluded.updated_at,
                    expires_at = excluded.expires_at
                """,
                (
                    namespace,
                    key,
                    payload,
                    now.isoformat(),
                    now.isoformat(),
                    expires_at.isoformat() if expires_at else None,
                ),
            )
            self._connection.commit()
            entry = self.get(namespace, key)
        if entry is None:
            raise StorageError("SQLite upsert did not produce a record")
        return entry

    def get(self, namespace: str, key: str) -> StorageEntry | None:
        with self._lock:
            self._ensure_open()
            row = self._connection.execute(
                """SELECT namespace, record_key, payload, created_at, updated_at,
                          expires_at
                   FROM persistence_records
                   WHERE namespace = ? AND record_key = ?""",
                (namespace, key),
            ).fetchone()
        return _entry(row) if row else None

    def delete(self, namespace: str, key: str) -> bool:
        with self._lock:
            self._ensure_open()
            cursor = self._connection.execute(
                """DELETE FROM persistence_records
                   WHERE namespace = ? AND record_key = ?""",
                (namespace, key),
            )
            self._connection.commit()
            return cursor.rowcount > 0

    def list(self, namespace: str) -> tuple[StorageEntry, ...]:
        with self._lock:
            self._ensure_open()
            rows = self._connection.execute(
                """SELECT namespace, record_key, payload, created_at, updated_at,
                          expires_at
                   FROM persistence_records
                   WHERE namespace = ? ORDER BY record_key""",
                (namespace,),
            ).fetchall()
        return tuple(_entry(row) for row in rows)

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                self._connection.close()
                self._closed = True

    def health_check(self) -> bool:
        with self._lock:
            if self._closed:
                return False
            try:
                row = cast(
                    tuple[int] | None,
                    self._connection.execute("SELECT 1").fetchone(),
                )
            except sqlite3.Error:
                return False
        return row == (1,)

    def _ensure_open(self) -> None:
        if self._closed:
            raise StorageError("SQLite storage is closed")


def _entry(row: tuple[str, str, str, str, str, str | None]) -> StorageEntry:
    return StorageEntry(
        namespace=row[0],
        key=row[1],
        payload=row[2],
        created_at=datetime.fromisoformat(row[3]),
        updated_at=datetime.fromisoformat(row[4]),
        expires_at=datetime.fromisoformat(row[5]) if row[5] else None,
    )
