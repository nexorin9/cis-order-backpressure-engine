"""Audit log rotation utilities."""
import json
import threading
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional


class AuditRotation:
    """Audit log rotation by size or time."""

    def __init__(self, base_dir: str = "data/audit",
                 max_size_mb: int = 10, max_age_hours: int = 24):
        self.base_dir = Path(base_dir)
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.max_age = timedelta(hours=max_age_hours)
        self._lock = threading.Lock()

    def _get_archived_files(self, event_type: str) -> list[Path]:
        pattern = f"{event_type}_*.jsonl"
        return sorted(self.base_dir.glob(pattern))

    def rotate_by_size(self, event_type: str) -> Optional[Path]:
        """Rotate if current file exceeds max size."""
        with self._lock:
            current = self.base_dir / f"{event_type}.jsonl"
            if not current.exists():
                return None

            if current.stat().st_size < self.max_size_bytes:
                return None

            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            archive = self.base_dir / f"{event_type}_{ts}.jsonl"
            current.rename(archive)
            return archive

    def rotate_by_age(self, event_type: str) -> list[Path]:
        """Archive old rotated files."""
        with self._lock:
            archived = []
            cutoff = datetime.now() - self.max_age

            for path in self._get_archived_files(event_type):
                mtime = datetime.fromtimestamp(path.stat().st_mtime)
                if mtime < cutoff:
                    archived.append(path)
                    path.unlink()

            return archived

    def cleanup_empty_dirs(self) -> None:
        """Remove base_dir if empty after rotation."""
        with self._lock:
            for child in self.base_dir.iterdir():
                if child.is_dir() and not any(child.iterdir()):
                    child.rmdir()
            if self.base_dir.exists() and not any(self.base_dir.iterdir()):
                self.base_dir.rmdir()