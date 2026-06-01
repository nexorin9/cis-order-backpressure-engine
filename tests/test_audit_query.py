"""Tests for audit/query.py."""
import json
import tempfile
from pathlib import Path

import pytest

import sys
from pathlib import Path as P
PROJECT_ROOT = P(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from audit.query import AuditQuery
from audit.fields import EventType


@pytest.fixture
def temp_audit_dir():
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def query(temp_audit_dir):
    return AuditQuery(base_dir=str(temp_audit_dir))


@pytest.fixture
def populated_audit_dir(temp_audit_dir):
    """Create audit dir with sample JSONL files."""
    # Create timeout events
    timeout_path = temp_audit_dir / f"{EventType.TIMEOUT}.jsonl"
    timeout_data = [
        {"event_type": EventType.TIMEOUT, "actor": "user_001", "timestamp": "2026-06-01T10:00:00",
         "action": "timeout", "result": "escalated", "order_id": "ORD001", "dept": "ICU"},
        {"event_type": EventType.TIMEOUT, "actor": "user_002", "timestamp": "2026-06-01T11:00:00",
         "action": "timeout", "result": "escalated", "order_id": "ORD002", "dept": "CARDIO"},
    ]
    with open(timeout_path, "w", encoding="utf-8") as f:
        for entry in timeout_data:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    # Create order_submitted events
    submitted_path = temp_audit_dir / f"{EventType.ORDER_SUBMITTED}.jsonl"
    submitted_data = [
        {"event_type": EventType.ORDER_SUBMITTED, "actor": "user_001", "timestamp": "2026-06-01T09:00:00",
         "action": "submitted", "result": "pending", "order_id": "ORD001", "dept": "ICU"},
    ]
    with open(submitted_path, "w", encoding="utf-8") as f:
        for entry in submitted_data:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    yield temp_audit_dir


def test_query_by_order_id(populated_audit_dir):
    query = AuditQuery(base_dir=str(populated_audit_dir))
    results = query.query_by_order_id("ORD001")
    assert len(results) == 2  # timeout + order_submitted
    assert all(r["order_id"] == "ORD001" for r in results)


def test_query_by_actor(populated_audit_dir):
    query = AuditQuery(base_dir=str(populated_audit_dir))
    results = query.query_by_actor("user_001")
    assert len(results) == 2  # timeout + order_submitted
    assert all("user_001" in r["actor"] for r in results)


def test_query_by_event_type(populated_audit_dir):
    query = AuditQuery(base_dir=str(populated_audit_dir))
    results = query.query_by_event_type(EventType.TIMEOUT)
    assert len(results) == 2
    assert all(r["event_type"] == EventType.TIMEOUT for r in results)


def test_query_by_time_range(populated_audit_dir):
    query = AuditQuery(base_dir=str(populated_audit_dir))
    # populated has ORDER_SUBMITTED at 09:00, TIMEOUT at 10:00 and 11:00
    # Use a range that only captures the 10:00 TIMEOUT
    results = query.query_by_time_range("2026-06-01T09:59:00", "2026-06-01T10:30:00")
    assert len(results) == 1
    assert results[0]["order_id"] == "ORD001"
    assert results[0]["event_type"] == EventType.TIMEOUT


def test_query_by_status(populated_audit_dir):
    query = AuditQuery(base_dir=str(populated_audit_dir))
    results = query.query_by_status("escalated")
    assert len(results) == 2
    assert all(r["result"] == "escalated" for r in results)


def test_query_combined(populated_audit_dir):
    query = AuditQuery(base_dir=str(populated_audit_dir))
    results = query.query_combined(
        order_id="ORD001",
        event_type=EventType.TIMEOUT
    )
    assert len(results) == 1
    assert results[0]["order_id"] == "ORD001"
    assert results[0]["event_type"] == EventType.TIMEOUT


def test_query_empty_result(temp_audit_dir):
    query = AuditQuery(base_dir=str(temp_audit_dir))
    results = query.query_by_order_id("NONEXISTENT")
    assert results == []


def test_query_nonexistent_event_type(temp_audit_dir):
    query = AuditQuery(base_dir=str(temp_audit_dir))
    results = query.query_by_event_type("nonexistent_event")
    assert results == []


def test_results_sorted_by_timestamp_desc(temp_audit_dir):
    """Results should be sorted by timestamp descending (newest first)."""
    # Create events with different timestamps
    timeout_path = temp_audit_dir / f"{EventType.TIMEOUT}.jsonl"
    data = [
        {"event_type": EventType.TIMEOUT, "actor": "early", "timestamp": "2026-06-01T08:00:00",
         "action": "t", "result": "r", "order_id": "ORD_TIME"},
        {"event_type": EventType.TIMEOUT, "actor": "late", "timestamp": "2026-06-01T12:00:00",
         "action": "t", "result": "r", "order_id": "ORD_TIME"},
        {"event_type": EventType.TIMEOUT, "actor": "middle", "timestamp": "2026-06-01T10:00:00",
         "action": "t", "result": "r", "order_id": "ORD_TIME"},
    ]
    with open(timeout_path, "w", encoding="utf-8") as f:
        for entry in data:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    query = AuditQuery(base_dir=str(temp_audit_dir))
    results = query.query_by_order_id("ORD_TIME")
    assert results[0]["actor"] == "late"
    assert results[1]["actor"] == "middle"
    assert results[2]["actor"] == "early"