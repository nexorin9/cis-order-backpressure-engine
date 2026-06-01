"""Audit log JSONL writer - thread-safe append."""
import os
import json
import threading
from pathlib import Path
from datetime import datetime
from typing import Optional, Callable

from .fields import AuditFieldModel


class AuditWriter:
    """Thread-safe JSONL audit log writer."""

    def __init__(self, base_dir: str = "data/audit", rotation_size_mb: int = 10):
        self.base_dir = Path(base_dir)
        self.rotation_size_bytes = rotation_size_mb * 1024 * 1024
        self._lock = threading.Lock()
        self._current_file: Optional[Path] = None
        self._current_size = 0
        self._ensure_base_dir()

    def _ensure_base_dir(self) -> None:
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _get_log_path(self, event_type: str) -> Path:
        return self.base_dir / f"{event_type}.jsonl"

    def _should_rotate(self, path: Path) -> bool:
        if not path.exists():
            return False
        return path.stat().st_size >= self.rotation_size_bytes

    def _get_new_file(self, event_type: str) -> Path:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        return self.base_dir / f"{event_type}_{ts}.jsonl"

    def write(self, event: AuditFieldModel, extra: Optional[dict] = None) -> Path:
        """Write an audit log entry (thread-safe)."""
        with self._lock:
            path = self._get_log_path(event.event_type)

            if self._should_rotate(path):
                new_path = self._get_new_file(event.event_type)
                path.rename(new_path)
                path = self._get_log_path(event.event_type)

            if path != self._current_file:
                self._current_file = path
                self._current_size = 0

            record = event.model_dump(mode="json")
            if extra:
                record.update(extra)

            line = json.dumps(record, ensure_ascii=False) + "\n"
            with open(path, "a", encoding="utf-8") as f:
                f.write(line)
                self._current_size += len(line.encode("utf-8"))

            return path

    def write_from_dict(self, data: dict) -> Path:
        """Write from a dict (for backward compatibility)."""
        event = AuditFieldModel(**data)
        return self.write(event)

    def append(self, event_type: str, actor: str, action: str, result: str,
              order_id: Optional[str] = None, reviewer_id: Optional[str] = None,
              dept: Optional[str] = None, details: Optional[dict] = None,
              signature_hash: Optional[str] = None) -> Path:
        """Convenience method for appending a log entry."""
        event = AuditFieldModel(
            event_type=event_type,
            actor=actor,
            timestamp=datetime.now().isoformat(),
            action=action,
            result=result,
            order_id=order_id,
            reviewer_id=reviewer_id,
            dept=dept,
            details=details,
            signature_hash=signature_hash,
        )
        return self.write(event)

    def read_all(self, event_type: str) -> list[dict]:
        """Read all entries for an event type."""
        path = self._get_log_path(event_type)
        if not path.exists():
            return []

        entries = []
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    entries.append(json.loads(line))
        return entries

    def iter_all(self, event_type: str) -> list[dict]:
        """Alias for read_all."""
        return self.read_all(event_type)