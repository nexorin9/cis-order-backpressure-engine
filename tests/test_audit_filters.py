"""Tests for audit/filters.py."""
import pytest

from audit.filters import AuditFilters


@pytest.fixture
def sample_records():
    return [
        {"order_id": "ORD001", "actor": "user_chen", "timestamp": "2026-06-01T10:00:00",
         "event_type": "timeout", "result": "escalated", "dept": "ICU"},
        {"order_id": "ORD002", "actor": "user_zhang", "timestamp": "2026-06-01T11:00:00",
         "event_type": "order_submitted", "result": "pending", "dept": "CARDIO"},
        {"order_id": "ORD003", "actor": "user_chen", "timestamp": "2026-06-01T12:00:00",
         "event_type": "timeout", "result": "resolved", "dept": "ICU"},
        {"order_id": "ORD001", "actor": "user_wang", "timestamp": "2026-06-01T09:00:00",
         "event_type": "order_submitted", "result": "pending", "dept": "NEURO"},
    ]


def test_add_order_id_filter(sample_records):
    filters = AuditFilters().add_order_id_filter("ORD001")
    result = filters.apply(sample_records)
    assert len(result) == 2
    assert all(r["order_id"] == "ORD001" for r in result)


def test_add_actor_filter_partial(sample_records):
    filters = AuditFilters().add_actor_filter("chen")
    result = filters.apply(sample_records)
    assert len(result) == 2
    assert all("chen" in r["actor"] for r in result)


def test_add_actor_filter_exact(sample_records):
    filters = AuditFilters().add_actor_filter("user_chen", exact=True)
    result = filters.apply(sample_records)
    assert len(result) == 2
    assert all(r["actor"] == "user_chen" for r in result)


def test_add_time_range_filter(sample_records):
    filters = AuditFilters().add_time_range_filter(
        start="2026-06-01T10:00:00",
        end="2026-06-01T11:30:00"
    )
    result = filters.apply(sample_records)
    assert len(result) == 2
    assert all("2026-06-01T10" <= r["timestamp"] <= "2026-06-01T11:30" for r in result)


def test_add_event_type_filter(sample_records):
    filters = AuditFilters().add_event_type_filter("timeout")
    result = filters.apply(sample_records)
    assert len(result) == 2
    assert all(r["event_type"] == "timeout" for r in result)


def test_add_status_filter(sample_records):
    filters = AuditFilters().add_status_filter("pending")
    result = filters.apply(sample_records)
    assert len(result) == 2
    assert all(r["result"] == "pending" for r in result)


def test_add_dept_filter(sample_records):
    filters = AuditFilters().add_dept_filter("ICU")
    result = filters.apply(sample_records)
    assert len(result) == 2
    assert all(r["dept"] == "ICU" for r in result)


def test_chained_filters(sample_records):
    """Test chaining multiple filters."""
    filters = (
        AuditFilters()
        .add_actor_filter("chen")
        .add_event_type_filter("timeout")
    )
    result = filters.apply(sample_records)
    assert len(result) == 2
    assert all("chen" in r["actor"] and r["event_type"] == "timeout" for r in result)


def test_custom_filter(sample_records):
    """Test custom filter function."""
    filters = AuditFilters().add_custom_filter(
        lambda r: r.get("dept") in ["ICU", "CARDIO"]
    )
    result = filters.apply(sample_records)
    assert len(result) == 3
    assert all(r["dept"] in ["ICU", "CARDIO"] for r in result)


def test_clear_filters(sample_records):
    filters = (
        AuditFilters()
        .add_actor_filter("chen")
        .add_event_type_filter("timeout")
    )
    assert filters.count() == 2
    filters.clear()
    assert filters.count() == 0
    result = filters.apply(sample_records)
    assert len(result) == len(sample_records)


def test_empty_filter_result(sample_records):
    """When no records match, return empty list."""
    filters = AuditFilters().add_order_id_filter("NONEXISTENT")
    result = filters.apply(sample_records)
    assert result == []


def test_apply_with_no_filters(sample_records):
    """With no filters, return all records."""
    filters = AuditFilters()
    result = filters.apply(sample_records)
    assert len(result) == len(sample_records)