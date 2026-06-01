"""Unit tests for HIS order event ingestion layer."""

import json
import os
import tempfile
from datetime import datetime, timedelta

import pytest

from ingest.models import (
    OrderEvent,
    ConfirmStatus,
    ReviewerStatus,
    PatientRiskLevel,
)
from ingest.his_parser import (
    HISParser,
    HISParserError,
    MissingFieldError,
    InvalidFieldError,
    InvalidEnumError,
    parse_line,
    parse_file,
)
from ingest.synthetic_data import (
    generate_order_event,
    generate_valid_events,
    generate_edge_case_events,
    generate_jsonl_file,
    events_to_jsonl,
)


class TestOrderEventModel:
    """Tests for OrderEvent Pydantic model."""

    def test_valid_order_event(self):
        """Test creating a valid order event."""
        event = OrderEvent(
            order_id="ORD2025060100001",
            timestamp=datetime.now(),
            rule_result="hit",
            reviewer_id="PHARM_USER_001",
            confirm_status=ConfirmStatus.PENDING,
            dept="CARDIO",
            patient_risk_level=PatientRiskLevel.HIGH,
            drug_code="DRUG_A001",
            drug_name="某药品",
            order_type="normal",
        )
        assert event.order_id == "ORD2025060100001"
        assert event.rule_result == "hit"
        assert event.dept == "CARDIO"
        assert event.patient_risk_level == PatientRiskLevel.HIGH

    def test_rule_result_normalization(self):
        """Test rule_result values are normalized to lowercase."""
        event = OrderEvent(
            order_id="ORD001",
            timestamp=datetime.now(),
            rule_result="HIT",
            reviewer_id="USER001",
            confirm_status=ConfirmStatus.PENDING,
            dept="CARDIO",
            patient_risk_level=PatientRiskLevel.MEDIUM,
        )
        assert event.rule_result == "hit"

    def test_dept_normalization(self):
        """Test dept values are normalized to uppercase."""
        event = OrderEvent(
            order_id="ORD001",
            timestamp=datetime.now(),
            rule_result="hit",
            reviewer_id="USER001",
            confirm_status=ConfirmStatus.PENDING,
            dept="cardio",
            patient_risk_level=PatientRiskLevel.MEDIUM,
        )
        assert event.dept == "CARDIO"

    def test_invalid_rule_result_raises(self):
        """Test invalid rule_result raises ValueError."""
        with pytest.raises(ValueError, match="rule_result must be one of"):
            OrderEvent(
                order_id="ORD001",
                timestamp=datetime.now(),
                rule_result="invalid",
                reviewer_id="USER001",
                confirm_status=ConfirmStatus.PENDING,
                dept="CARDIO",
                patient_risk_level=PatientRiskLevel.MEDIUM,
            )

    def test_empty_dept_raises(self):
        """Test empty dept raises ValueError."""
        with pytest.raises(ValueError, match="dept cannot be empty"):
            OrderEvent(
                order_id="ORD001",
                timestamp=datetime.now(),
                rule_result="hit",
                reviewer_id="USER001",
                confirm_status=ConfirmStatus.PENDING,
                dept="   ",
                patient_risk_level=PatientRiskLevel.MEDIUM,
            )

    def test_optional_fields(self):
        """Test optional fields can be None."""
        event = OrderEvent(
            order_id="ORD001",
            timestamp=datetime.now(),
            rule_result="hit",
            reviewer_id="USER001",
            confirm_status=ConfirmStatus.PENDING,
            dept="CARDIO",
            patient_risk_level=PatientRiskLevel.MEDIUM,
        )
        assert event.drug_code is None
        assert event.drug_name is None
        assert event.order_type is None

    def test_confirm_status_enum_values(self):
        """Test all ConfirmStatus enum values work."""
        for status in ConfirmStatus:
            event = OrderEvent(
                order_id=f"ORD_{status.value}",
                timestamp=datetime.now(),
                rule_result="hit",
                reviewer_id="USER001",
                confirm_status=status,
                dept="CARDIO",
                patient_risk_level=PatientRiskLevel.MEDIUM,
            )
            assert event.confirm_status == status


class TestHISParser:
    """Tests for HIS JSONL parser."""

    def test_parse_valid_line(self):
        """Test parsing a valid JSONL line."""
        line = json.dumps({
            "order_id": "ORD2025060100001",
            "timestamp": "2026-06-01T10:30:00",
            "rule_result": "hit",
            "reviewer_id": "PHARM_USER_001",
            "confirm_status": "pending",
            "dept": "CARDIO",
            "patient_risk_level": "high",
        })
        event = parse_line(line, 1)
        assert event.order_id == "ORD2025060100001"
        assert event.dept == "CARDIO"
        assert event.patient_risk_level == PatientRiskLevel.HIGH

    def test_parse_line_with_optional_fields(self):
        """Test parsing a line with optional fields."""
        line = json.dumps({
            "order_id": "ORD2025060100001",
            "timestamp": "2026-06-01T10:30:00",
            "rule_result": "hit",
            "reviewer_id": "PHARM_USER_001",
            "confirm_status": "pending",
            "dept": "ICU",
            "patient_risk_level": "critical",
            "drug_code": "DRUG_A001",
            "drug_name": "某药品",
            "order_type": "urgent",
        })
        event = parse_line(line, 1)
        assert event.drug_code == "DRUG_A001"
        assert event.drug_name == "某药品"
        assert event.order_type == "urgent"

    def test_missing_required_field(self):
        """Test missing required field raises MissingFieldError."""
        line = json.dumps({
            "order_id": "ORD2025060100001",
            # missing timestamp
            "rule_result": "hit",
            "reviewer_id": "PHARM_USER_001",
            "confirm_status": "pending",
            "dept": "CARDIO",
            "patient_risk_level": "high",
        })
        with pytest.raises(MissingFieldError, match="Missing required field 'timestamp'"):
            parse_line(line, 1)

    def test_invalid_enum_field(self):
        """Test invalid enum field raises InvalidEnumError."""
        line = json.dumps({
            "order_id": "ORD2025060100001",
            "timestamp": "2026-06-01T10:30:00",
            "rule_result": "hit",
            "reviewer_id": "PHARM_USER_001",
            "confirm_status": "invalid_status",
            "dept": "CARDIO",
            "patient_risk_level": "high",
        })
        with pytest.raises(InvalidEnumError, match="confirm_status"):
            parse_line(line, 1)

    def test_invalid_json_raises(self):
        """Test invalid JSON raises HISParserError."""
        with pytest.raises(HISParserError, match="Invalid JSON"):
            parse_line("not valid json", 1)

    def test_empty_line_raises(self):
        """Test empty line raises HISParserError."""
        with pytest.raises(HISParserError, match="Empty line"):
            parse_line("", 1)

    def test_parse_file_valid(self):
        """Test parsing a valid JSONL file."""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".jsonl", delete=False
        ) as f:
            f.write(json.dumps({
                "order_id": "ORD001",
                "timestamp": "2026-06-01T10:30:00",
                "rule_result": "hit",
                "reviewer_id": "USER001",
                "confirm_status": "pending",
                "dept": "CARDIO",
                "patient_risk_level": "high",
            }) + "\n")
            f.write(json.dumps({
                "order_id": "ORD002",
                "timestamp": "2026-06-01T10:31:00",
                "rule_result": "pass",
                "reviewer_id": "USER002",
                "confirm_status": "confirmed",
                "dept": "ICU",
                "patient_risk_level": "critical",
            }) + "\n")
            temp_path = f.name

        try:
            events = parse_file(temp_path, lenient=False)
            assert len(events) == 2
            assert events[0].order_id == "ORD001"
            assert events[1].order_id == "ORD002"
        finally:
            os.unlink(temp_path)

    def test_parse_file_with_errors_lenient(self):
        """Test parsing file with errors in lenient mode."""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".jsonl", delete=False
        ) as f:
            f.write(json.dumps({
                "order_id": "ORD001",
                "timestamp": "2026-06-01T10:30:00",
                "rule_result": "hit",
                "reviewer_id": "USER001",
                "confirm_status": "pending",
                "dept": "CARDIO",
                "patient_risk_level": "high",
            }) + "\n")
            f.write("invalid json line\n")  # error line
            f.write(json.dumps({
                "order_id": "ORD002",
                "timestamp": "2026-06-01T10:31:00",
                "rule_result": "pass",
                "reviewer_id": "USER002",
                "confirm_status": "confirmed",
                "dept": "ICU",
                "patient_risk_level": "critical",
            }) + "\n")
            temp_path = f.name

        try:
            events = parse_file(temp_path, lenient=True)
            assert len(events) == 2  # 2 valid events
        finally:
            os.unlink(temp_path)

    def test_his_parser_class(self):
        """Test HISParser class methods."""
        parser = HISParser(lenient=True)
        assert parser.lenient is True
        parser.clear_errors()
        assert len(parser.get_errors()) == 0


class TestSyntheticData:
    """Tests for synthetic data generator."""

    def test_generate_order_event(self):
        """Test generating a single order event."""
        event = generate_order_event(
            order_id="TEST_ORD_001",
            dept="CARDIO",
            patient_risk_level=PatientRiskLevel.HIGH,
        )
        assert event.order_id == "TEST_ORD_001"
        assert event.dept == "CARDIO"
        assert event.patient_risk_level == PatientRiskLevel.HIGH
        assert event.rule_result == "hit"

    def test_generate_valid_events_count(self):
        """Test generating multiple events."""
        events = generate_valid_events(count=50, timeout_rate=0.1)
        assert len(events) == 50

    def test_generate_valid_events_timeout_rate(self):
        """Test timeout rate is applied."""
        events = generate_valid_events(count=100, timeout_rate=0.3)
        timeout_count = sum(
            1 for e in events if e.confirm_status == ConfirmStatus.TIMEOUT
        )
        # Allow some variance due to randomness
        assert 20 <= timeout_count <= 40

    def test_generate_edge_case_events(self):
        """Test generating edge case events."""
        events = generate_edge_case_events()
        assert len(events) == 5
        statuses = {e.confirm_status for e in events}
        assert ConfirmStatus.EXEMPTED in statuses
        assert ConfirmStatus.CONFIRMED in statuses

    def test_events_to_jsonl(self):
        """Test converting events to JSONL format."""
        events = generate_valid_events(count=3)
        lines = list(events_to_jsonl(events))
        assert len(lines) == 3
        # Each line should be valid JSON
        for line in lines:
            data = json.loads(line)
            assert "order_id" in data

    def test_generate_jsonl_file(self):
        """Test generating a JSONL file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = os.path.join(tmpdir, "test_orders.jsonl")
            generate_jsonl_file(file_path, count=10)
            assert os.path.exists(file_path)
            # Verify file contents
            with open(file_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            assert len(lines) == 10
            # Verify each line is valid JSON
            for line in lines:
                json.loads(line)


class TestTimestampParsing:
    """Tests for timestamp parsing in parser."""

    def test_parse_iso_format_with_z(self):
        """Test parsing ISO format with Z suffix."""
        from ingest.his_parser import parse_timestamp
        dt = parse_timestamp("2026-06-01T10:30:00Z")
        assert dt.year == 2026
        assert dt.month == 6
        assert dt.day == 1

    def test_parse_iso_format_with_timezone(self):
        """Test parsing ISO format with timezone."""
        from ingest.his_parser import parse_timestamp
        dt = parse_timestamp("2026-06-01T10:30:00+08:00")
        assert dt.year == 2026
        assert dt.month == 6
        assert dt.day == 1

    def test_parse_iso_format_without_microseconds(self):
        """Test parsing ISO format without microseconds."""
        from ingest.his_parser import parse_timestamp
        dt = parse_timestamp("2026-06-01T10:30:00")
        assert dt.year == 2026
        assert dt.month == 6
        assert dt.day == 1

    def test_parse_invalid_timestamp(self):
        """Test parsing invalid timestamp raises error."""
        from ingest.his_parser import parse_timestamp, InvalidFieldError
        with pytest.raises(InvalidFieldError):
            parse_timestamp("not a timestamp")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])