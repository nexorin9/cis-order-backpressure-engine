"""Tests for audit/writer.py."""
import json
import os
import tempfile
import threading
import time
from pathlib import Path

import pytest

import sys
from pathlib import Path as P
PROJECT_ROOT = P(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from audit.fields import AuditFieldModel, EventType
from audit.writer import AuditWriter


@pytest.fixture
def temp_audit_dir():
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def writer(temp_audit_dir):
    return AuditWriter(base_dir=str(temp_audit_dir))


def test_write_single_entry(writer, temp_audit_dir):
    event = AuditFieldModel(
        event_type=EventType.TIMEOUT,
        actor="system",
        timestamp="2026-06-01T10:00:00",
        action="order_timeout",
        result="escalation_triggered",
        order_id="ORD001",
        dept="ICU",
    )
    path = writer.write(event)
    assert path.exists()
    entries = writer.read_all(EventType.TIMEOUT)
    assert len(entries) == 1
    assert entries[0]["order_id"] == "ORD001"


def test_write_multiple_entries(writer, temp_audit_dir):
    for i in range(3):
        event = AuditFieldModel(
            event_type=EventType.ORDER_SUBMITTED,
            actor=f"user_{i}",
            timestamp=f"2026-06-01T10:0{i}:00",
            action="order_submitted",
            result="pending",
        )
        writer.write(event)

    entries = writer.read_all(EventType.ORDER_SUBMITTED)
    assert len(entries) == 3


def test_append_method(writer, temp_audit_dir):
    path = writer.append(
        event_type=EventType.ESCALATION_TRIGGERED,
        actor="system",
        action="escalation_triggered",
        result="L2_notified",
        order_id="ORD002",
        dept="CARDIO",
    )
    assert path.exists()
    entries = writer.read_all(EventType.ESCALATION_TRIGGERED)
    assert len(entries) == 1
    assert entries[0]["dept"] == "CARDIO"


def test_thread_safety(writer, temp_audit_dir):
    errors = []

    def write_entries(count):
        try:
            for i in range(count):
                event = AuditFieldModel(
                    event_type=EventType.TIMEOUT,
                    actor=f"thread_{threading.current_thread().name}",
                    timestamp=f"2026-06-01T10:{i % 60:02d}:00",
                    action=f"action_{i}",
                    result="result",
                )
                writer.write(event)
        except Exception as e:
            errors.append(e)

    threads = [threading.Thread(target=write_entries, args=(20,), name=f"T{i}") for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors, f"Thread errors: {errors}"
    entries = writer.read_all(EventType.TIMEOUT)
    assert len(entries) == 80


def test_write_from_dict(writer, temp_audit_dir):
    data = {
        "event_type": EventType.ORDER_CONFIRMED,
        "actor": "dr_chen",
        "timestamp": "2026-06-01T10:00:00",
        "action": "order_confirmed",
        "result": "success",
        "order_id": "ORD003",
    }
    path = writer.write_from_dict(data)
    assert path.exists()
    entries = writer.read_all(EventType.ORDER_CONFIRMED)
    assert len(entries) == 1
    assert entries[0]["actor"] == "dr_chen"


def test_rotation_trigger(writer, temp_audit_dir):
    writer._rotation_size_bytes = 200
    for i in range(10):
        event = AuditFieldModel(
            event_type=EventType.TIMEOUT,
            actor=f"user_{i}",
            timestamp=f"2026-06-01T10:{i:02d}:00",
            action=f"action_{i}",
            result="result",
        )
        writer.write(event)

    current = temp_audit_dir / f"{EventType.TIMEOUT}.jsonl"
    archived_files = list(temp_audit_dir.glob(f"{EventType.TIMEOUT}_*.jsonl"))
    assert current.exists()
    assert current.stat().st_size > 0, "current file should have content"


def test_read_nonexistent_event_type(writer):
    entries = writer.read_all("nonexistent_event")
    assert entries == []


def test_write_with_details(writer, temp_audit_dir):
    event = AuditFieldModel(
        event_type=EventType.STRATEGY_EXECUTED,
        actor="system",
        timestamp="2026-06-01T10:00:00",
        action="strategy_executed",
        result="allow",
        details={"strategy": "allow", "grace_used": False},
    )
    path = writer.write(event, extra={"extra_field": "extra_value"})
    entries = writer.read_all(EventType.STRATEGY_EXECUTED)
    assert len(entries) == 1
    assert entries[0]["details"]["strategy"] == "allow"
    assert entries[0]["extra_field"] == "extra_value"