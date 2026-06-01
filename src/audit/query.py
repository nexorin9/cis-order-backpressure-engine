"""Audit log query interface - SQLite FTS or JSONL scan."""
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from .fields import EventType


class AuditQuery:
    """Audit log query interface supporting JSONL scan and SQLite FTS."""

    def __init__(self, base_dir: str = "data/audit", use_sqlite: bool = False):
        self.base_dir = Path(base_dir)
        self.use_sqlite = use_sqlite
        self._sqlite_db_path = self.base_dir / "audit_query.db"
        self._conn: Optional[sqlite3.Connection] = None

        if self.use_sqlite:
            self._init_sqlite()

    def _init_sqlite(self) -> None:
        """Initialize SQLite FTS table for audit logs."""
        self._conn = sqlite3.connect(str(self._sqlite_db_path))
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL,
                actor TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                action TEXT NOT NULL,
                result TEXT NOT NULL,
                signature_hash TEXT,
                order_id TEXT,
                reviewer_id TEXT,
                dept TEXT,
                details TEXT
            )
        """)
        self._conn.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS audit_fts USING fts5(
                event_type, actor, action, result, order_id, reviewer_id, dept,
                content=audit_logs, content_rowid=id
            )
        """)
        self._conn.commit()

    def _index_jsonl_to_sqlite(self, event_type: Optional[str] = None) -> None:
        """Index JSONL files into SQLite for faster querying."""
        if not self._conn:
            return

        event_types = [event_type] if event_type else self._get_all_event_types()

        for et in event_types:
            path = self.base_dir / f"{et}.jsonl"
            if not path.exists():
                continue

            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    record = json.loads(line)
                    self._conn.execute("""
                        INSERT INTO audit_logs (
                            event_type, actor, timestamp, action, result,
                            signature_hash, order_id, reviewer_id, dept, details
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        record.get("event_type"),
                        record.get("actor"),
                        record.get("timestamp"),
                        record.get("action"),
                        record.get("result"),
                        record.get("signature_hash"),
                        record.get("order_id"),
                        record.get("reviewer_id"),
                        record.get("dept"),
                        json.dumps(record.get("details")) if record.get("details") else None,
                    ))
        self._conn.commit()

    def _get_all_event_types(self) -> list[str]:
        """Get all event types from JSONL files in base_dir."""
        event_types = []
        if not self.base_dir.exists():
            return event_types
        for f in self.base_dir.iterdir():
            if f.suffix == ".jsonl" and not f.name.startswith("."):
                event_types.append(f.stem)
        return event_types

    def query_by_order_id(self, order_id: str) -> list[dict]:
        """Query audit logs by order_id."""
        return self._query({"order_id": order_id})

    def query_by_actor(self, actor: str) -> list[dict]:
        """Query audit logs by actor."""
        return self._query({"actor": actor})

    def query_by_time_range(self, start: str, end: str) -> list[dict]:
        """Query audit logs within a time range (ISO format strings)."""
        return self._query({"start": start, "end": end})

    def query_by_event_type(self, event_type: str) -> list[dict]:
        """Query audit logs by event type."""
        return self._query({"event_type": event_type})

    def query_by_status(self, status: str) -> list[dict]:
        """Query audit logs by status (maps to result field)."""
        return self._query({"result": status})

    def _query(self, filters: dict) -> list[dict]:
        """Execute query with given filters on JSONL files."""
        results = []
        event_types = self._get_all_event_types()

        for et in event_types:
            path = self.base_dir / f"{et}.jsonl"
            if not path.exists():
                continue

            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        record = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    if self._matches_filters(record, filters):
                        results.append(record)

        # Sort by timestamp descending
        results.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        return results

    def _matches_filters(self, record: dict, filters: dict) -> bool:
        """Check if a record matches all filters."""
        if "order_id" in filters:
            if record.get("order_id") != filters["order_id"]:
                return False
        if "actor" in filters:
            if filters["actor"].lower() not in record.get("actor", "").lower():
                return False
        if "event_type" in filters:
            if record.get("event_type") != filters["event_type"]:
                return False
        if "result" in filters:
            if record.get("result") != filters["result"]:
                return False
        if "start" in filters and "end" in filters:
            ts = record.get("timestamp", "")
            if ts < filters["start"] or ts > filters["end"]:
                return False
        return True

    def query_combined(self, order_id: Optional[str] = None,
                       actor: Optional[str] = None,
                       start: Optional[str] = None,
                       end: Optional[str] = None,
                       event_type: Optional[str] = None,
                       status: Optional[str] = None) -> list[dict]:
        """Query with multiple combined filters."""
        filters = {}
        if order_id:
            filters["order_id"] = order_id
        if actor:
            filters["actor"] = actor
        if start:
            filters["start"] = start
        if end:
            filters["end"] = end
        if event_type:
            filters["event_type"] = event_type
        if status:
            filters["result"] = status
        return self._query(filters)

    def close(self) -> None:
        """Close SQLite connection if used."""
        if self._conn:
            self._conn.close()
            self._conn = None