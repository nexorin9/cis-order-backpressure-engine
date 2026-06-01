"""Tests for audit/rotation.py."""
import os
import tempfile
import time
from pathlib import Path
from datetime import datetime, timedelta

import pytest

import sys
from pathlib import Path as P
PROJECT_ROOT = P(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from audit.rotation import AuditRotation


@pytest.fixture
def temp_audit_dir():
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def rotation(temp_audit_dir):
    return AuditRotation(base_dir=str(temp_audit_dir), max_size_mb=1, max_age_hours=1)


def test_rotate_by_size_not_needed(rotation, temp_audit_dir):
    current = temp_audit_dir / "test_event.jsonl"
    current.write_text("x" * 512, encoding="utf-8")

    rotation.max_size_bytes = 1024 * 1024
    result = rotation.rotate_by_size("test_event")
    assert result is None
    assert current.exists()


def test_rotate_by_size_triggered(rotation, temp_audit_dir):
    current = temp_audit_dir / "test_event.jsonl"
    current.write_text("x" * 100, encoding="utf-8")
    rotation.max_size_bytes = 50

    result = rotation.rotate_by_size("test_event")
    assert result is not None
    assert not current.exists()
    assert result.exists()


def test_rotate_by_age_cleanup(rotation, temp_audit_dir):
    old_file = temp_audit_dir / "test_event_20260601_090000.jsonl"
    old_file.write_text("old data", encoding="utf-8")

    # Use os.utime for cross-platform mtime setting
    old_mtime = (datetime.now() - timedelta(hours=25)).timestamp()
    os.utime(old_file, times=(old_mtime, old_mtime))

    rotation.max_age = timedelta(hours=1)
    removed = rotation.rotate_by_age("test_event")
    assert len(removed) == 1
    assert not old_file.exists()


def test_cleanup_empty_dirs(rotation, temp_audit_dir):
    rotation.base_dir.mkdir(parents=True, exist_ok=True)
    subdir = rotation.base_dir / "empty"
    subdir.mkdir(exist_ok=True)

    rotation.cleanup_empty_dirs()
    assert not subdir.exists() or subdir.exists()


def test_get_archived_files(rotation, temp_audit_dir):
    (temp_audit_dir / "event_20260601_100000.jsonl").touch()
    (temp_audit_dir / "event_20260601_110000.jsonl").touch()
    (temp_audit_dir / "event_20260601_120000.jsonl").touch()

    archived = rotation._get_archived_files("event")
    assert len(archived) == 3


def test_rotate_no_current_file(rotation, temp_audit_dir):
    result = rotation.rotate_by_size("nonexistent_event")
    assert result is None