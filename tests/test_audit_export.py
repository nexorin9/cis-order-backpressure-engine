"""Tests for audit/export.py."""
import json
import tempfile
from pathlib import Path

import pytest

import sys
from pathlib import Path as P
PROJECT_ROOT = P(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from audit.export import AuditExporter
from audit.fields import EventType


@pytest.fixture
def temp_audit_dir():
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def populated_audit_dir(temp_audit_dir):
    """Create audit dir with sample JSONL files."""
    timeout_path = temp_audit_dir / f"{EventType.TIMEOUT}.jsonl"
    timeout_data = [
        {"event_type": EventType.TIMEOUT, "actor": "user_chen", "timestamp": "2026-06-01T10:00:00",
         "action": "timeout", "result": "escalated", "order_id": "ORD001", "dept": "ICU"},
        {"event_type": EventType.TIMEOUT, "actor": "user_zhang", "timestamp": "2026-06-01T11:00:00",
         "action": "timeout", "result": "resolved", "order_id": "ORD002", "dept": "CARDIO"},
    ]
    with open(timeout_path, "w", encoding="utf-8") as f:
        for entry in timeout_data:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    order_sub_path = temp_audit_dir / f"{EventType.ORDER_SUBMITTED}.jsonl"
    order_data = [
        {"event_type": EventType.ORDER_SUBMITTED, "actor": "user_chen", "timestamp": "2026-06-01T09:00:00",
         "action": "submitted", "result": "pending", "order_id": "ORD001", "dept": "ICU"},
    ]
    with open(order_sub_path, "w", encoding="utf-8") as f:
        for entry in order_data:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    yield temp_audit_dir


def test_export_to_json(populated_audit_dir, temp_audit_dir):
    exporter = AuditExporter(base_dir=str(populated_audit_dir))
    output_path = str(temp_audit_dir / "export.json")

    count = exporter.export_to_json(output_path, order_id="ORD001")
    assert count == 2  # timeout + order_submitted for ORD001

    with open(output_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        assert data["record_count"] == 2
        assert data["filters"]["order_id"] == "ORD001"
        assert len(data["records"]) == 2


def test_export_to_csv(populated_audit_dir, temp_audit_dir):
    exporter = AuditExporter(base_dir=str(populated_audit_dir))
    output_path = str(temp_audit_dir / "export.csv")

    count = exporter.export_to_csv(output_path, order_id="ORD001")
    assert count == 2

    with open(output_path, "r", encoding="utf-8") as f:
        lines = f.readlines()
        assert len(lines) == 3  # header + 2 records


def test_export_with_event_type_filter(populated_audit_dir, temp_audit_dir):
    exporter = AuditExporter(base_dir=str(populated_audit_dir))
    output_path = str(temp_audit_dir / "filtered.json")

    count = exporter.export_to_json(output_path, event_type=EventType.TIMEOUT)
    assert count == 2

    with open(output_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        assert all(r["event_type"] == EventType.TIMEOUT for r in data["records"])


def test_export_with_time_range(populated_audit_dir, temp_audit_dir):
    exporter = AuditExporter(base_dir=str(populated_audit_dir))
    output_path = str(temp_audit_dir / "timeFiltered.json")

    # populated_audit_dir has timeout at 10:00 and 11:00, both in range 10:00-12:00
    count = exporter.export_to_json(
        output_path,
        start="2026-06-01T10:00:00",
        end="2026-06-01T11:30:00"
    )
    assert count == 2  # both 10:00 and 11:00 fall in range


def test_export_order_audit_chain(populated_audit_dir, temp_audit_dir):
    exporter = AuditExporter(base_dir=str(populated_audit_dir))
    result = exporter.export_order_audit_chain("ORD001", str(temp_audit_dir))

    assert result["order_id"] == "ORD001"
    assert Path(result["json_path"]).exists()
    assert Path(result["csv_path"]).exists()
    assert result["json_record_count"] == 2
    assert result["csv_record_count"] == 2


def test_export_creates_parent_dirs(temp_audit_dir):
    """Export should create parent directories if they don't exist."""
    exporter = AuditExporter(base_dir=str(temp_audit_dir))
    output_path = str(temp_audit_dir / "subdir" / "export.json")

    count = exporter.export_to_json(output_path)
    assert count == 0  # no data
    assert Path(output_path).parent.exists()


def test_export_empty_result(temp_audit_dir):
    """Export with no matching records should still create file."""
    exporter = AuditExporter(base_dir=str(temp_audit_dir))
    output_path = str(temp_audit_dir / "empty.json")

    count = exporter.export_to_json(output_path, order_id="NONEXISTENT")
    assert count == 0
    assert Path(output_path).exists()