"""Audit log multi-condition filters."""
from datetime import datetime
from typing import Optional, Callable


class AuditFilters:
    """Filter builder for audit log queries."""

    def __init__(self):
        self._filters: list[Callable[[dict], bool]] = []

    def add_order_id_filter(self, order_id: str) -> "AuditFilters":
        """Filter by exact order_id match."""
        self._filters.append(lambda r: r.get("order_id") == order_id)
        return self

    def add_actor_filter(self, actor: str, exact: bool = False) -> "AuditFilters":
        """Filter by actor, supports partial match."""
        if exact:
            self._filters.append(lambda r: r.get("actor") == actor)
        else:
            self._filters.append(lambda r: actor.lower() in r.get("actor", "").lower())
        return self

    def add_time_range_filter(self, start: Optional[str] = None,
                              end: Optional[str] = None) -> "AuditFilters":
        """Filter by timestamp range (ISO format)."""
        def match(record: dict) -> bool:
            ts = record.get("timestamp", "")
            if start and ts < start:
                return False
            if end and ts > end:
                return False
            return True
        self._filters.append(match)
        return self

    def add_event_type_filter(self, event_type: str) -> "AuditFilters":
        """Filter by event type (exact match)."""
        self._filters.append(lambda r: r.get("event_type") == event_type)
        return self

    def add_status_filter(self, status: str) -> "AuditFilters":
        """Filter by result status (exact match)."""
        self._filters.append(lambda r: r.get("result") == status)
        return self

    def add_dept_filter(self, dept: str) -> "AuditFilters":
        """Filter by department."""
        self._filters.append(lambda r: r.get("dept") == dept)
        return self

    def add_custom_filter(self, predicate: Callable[[dict], bool]) -> "AuditFilters":
        """Add a custom filter function."""
        self._filters.append(predicate)
        return self

    def apply(self, records: list[dict]) -> list[dict]:
        """Apply all filters to a list of records."""
        result = records
        for f in self._filters:
            result = [r for r in result if f(r)]
        return result

    def clear(self) -> "AuditFilters":
        """Clear all filters."""
        self._filters = []
        return self

    def count(self) -> int:
        """Return number of filters applied."""
        return len(self._filters)