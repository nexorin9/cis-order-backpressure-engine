"""Tests for engine/escalation.py - EscalationExecutor."""

import pytest
from datetime import datetime
from unittest.mock import MagicMock

import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from engine.escalation import EscalationExecutor


@pytest.fixture
def sample_escalation_config():
    """Sample escalation configuration."""
    return [
        {"level": "L1", "role": "pharmacist", "notify": "message"},
        {"level": "L2", "role": "dept_medical_chief", "notify": "message"},
        {"level": "L3", "role": "medical_affairs_duty", "notify": "sms"},
    ]


@pytest.fixture
def mock_audit_writer():
    """Create a mock audit writer."""
    return MagicMock()


@pytest.fixture
def executor(sample_escalation_config, mock_audit_writer):
    """Create an EscalationExecutor instance with mock audit writer."""
    return EscalationExecutor(sample_escalation_config, audit_writer=mock_audit_writer)


class TestEscalationExecutor:
    """Tests for EscalationExecutor."""

    def test_execute_triggers_all_higher_levels(self, executor, sample_escalation_config):
        """Test that execute() triggers all levels higher than current."""
        records = executor.execute(
            order_id="ORD001",
            current_level=0,  # Starting from 0, should trigger L1, L2, L3
            action="timeout",
            result="pending",
            actor="system",
        )

        # Should trigger all 3 levels since we're starting at level 0
        assert len(records) == 3
        assert records[0]["level"] == "L1"
        assert records[1]["level"] == "L2"
        assert records[2]["level"] == "L3"

    def test_execute_skips_current_level(self, executor):
        """Test that execute() skips levels <= current_level."""
        # current_level=1 means skip L1, trigger L2 and L3
        records = executor.execute(
            order_id="ORD002",
            current_level=1,
            action="timeout",
            result="pending",
            actor="system",
        )

        # Should trigger L2 and L3 only
        assert len(records) == 2
        assert records[0]["level"] == "L2"
        assert records[1]["level"] == "L3"

    def test_execute_returns_correct_fields(self, executor):
        """Test that execute() returns records with all required fields."""
        records = executor.execute(
            order_id="ORD003",
            current_level=0,
            action="timeout",
            result="pending",
            actor="test_actor",
        )

        for record in records:
            assert "order_id" in record
            assert "level" in record
            assert "role" in record
            assert "notify_method" in record
            assert "triggered_at" in record
            assert "response_at" in record
            assert "result" in record
            assert record["result"] == "pending"

    def test_execute_records_audit_log(self, executor, mock_audit_writer):
        """Test that execute() writes to audit log for each escalation."""
        executor.execute(
            order_id="ORD004",
            current_level=0,
            action="timeout",
            result="pending",
            actor="system",
        )

        # Should be called 3 times (once per escalation)
        assert mock_audit_writer.call_count == 3

        # Verify call arguments
        first_call = mock_audit_writer.call_args_list[0]
        assert first_call.kwargs["event_type"] == "escalation_triggered"
        assert first_call.kwargs["actor"] == "system"

    def test_record_response_updates_record(self, executor):
        """Test that record_response() updates the escalation record."""
        # First trigger some escalations
        executor.execute(
            order_id="ORD005",
            current_level=0,
            action="timeout",
            result="pending",
            actor="system",
        )

        # Now record a response
        executor.record_response(
            order_id="ORD005",
            level="L1",
            action_taken="confirmed",
            result="approved",
            actor="pharmacist_wang",
        )

        # Check the state was updated
        pending = executor.get_pending_escalations("ORD005")
        l1_pending = [r for r in pending if r["level"] == "L1"]
        # L1 should now be resolved (not in pending)
        assert len(l1_pending) == 0

    def test_record_response_writes_audit(self, executor, mock_audit_writer):
        """Test that record_response() writes to audit log."""
        executor.record_response(
            order_id="ORD006",
            level="L1",
            action_taken="confirmed",
            result="approved",
            actor="pharmacist_zhang",
        )

        mock_audit_writer.assert_called_once()
        call_kwargs = mock_audit_writer.call_args.kwargs
        assert call_kwargs["event_type"] == "escalation_response"
        assert call_kwargs["actor"] == "pharmacist_zhang"
        assert call_kwargs["action"] == "confirmed"

    def test_get_pending_escalations_filter_by_order(self, executor):
        """Test get_pending_escalations() with order_id filter."""
        executor.execute(
            order_id="ORD007",
            current_level=0,
            action="timeout",
            result="pending",
            actor="system",
        )

        executor.execute(
            order_id="ORD008",
            current_level=0,
            action="timeout",
            result="pending",
            actor="system",
        )

        # Get pending for ORD007 only
        pending_ord7 = executor.get_pending_escalations("ORD007")
        assert len(pending_ord7) == 3  # All 3 levels for ORD007

        # Get pending for ORD008 only
        pending_ord8 = executor.get_pending_escalations("ORD008")
        assert len(pending_ord8) == 3  # All 3 levels for ORD008

    def test_get_pending_escalations_no_filter(self, executor):
        """Test get_pending_escalations() without order_id filter."""
        executor.execute(
            order_id="ORD009",
            current_level=0,
            action="timeout",
            result="pending",
            actor="system",
        )

        # Without filter, returns all pending
        pending = executor.get_pending_escalations()
        assert len(pending) == 3

    def test_is_escalation_complete_false(self, executor):
        """Test is_escalation_complete() when escalations are pending."""
        executor.execute(
            order_id="ORD010",
            current_level=0,
            action="timeout",
            result="pending",
            actor="system",
        )

        assert executor.is_escalation_complete("ORD010") is False

    def test_is_escalation_complete_true_after_all_resolved(self, executor):
        """Test is_escalation_complete() after all levels resolved."""
        executor.execute(
            order_id="ORD011",
            current_level=0,
            action="timeout",
            result="pending",
            actor="system",
        )

        # Resolve all levels
        for level in ["L1", "L2", "L3"]:
            executor.record_response(
                order_id="ORD011",
                level=level,
                action_taken="confirmed",
                result="approved",
                actor="test_user",
            )

        assert executor.is_escalation_complete("ORD011") is True

    def test_execute_no_escalation_when_at_max_level(self, executor):
        """Test execute() when already at max level."""
        records = executor.execute(
            order_id="ORD012",
            current_level=3,  # Already at L3
            action="timeout",
            result="pending",
            actor="system",
        )

        assert len(records) == 0

    def test_get_level_number(self, executor):
        """Test _get_level_number() helper."""
        assert executor._get_level_number("L1") == 1
        assert executor._get_level_number("L2") == 2
        assert executor._get_level_number("L3") == 3
        assert executor._get_level_number("unknown") == 0

    def test_executor_without_audit_writer(self, sample_escalation_config):
        """Test EscalationExecutor works without audit_writer (None)."""
        executor = EscalationExecutor(sample_escalation_config, audit_writer=None)
        records = executor.execute(
            order_id="ORD_NO_AUDIT",
            current_level=0,
            action="timeout",
            result="pending",
            actor="system",
        )
        # Should still return records without error
        assert len(records) == 3


class TestEscalationExecutorIntegration:
    """Integration tests for escalation flow."""

    def test_full_escalation_flow(self, executor):
        """Test complete escalation flow: trigger -> respond -> complete."""
        order_id = "ORD_INTEG_001"

        # Step 1: Timeout occurs, trigger escalation
        records = executor.execute(
            order_id=order_id,
            current_level=0,
            action="timeout",
            result="pending",
            actor="system",
        )

        assert len(records) == 3
        assert not executor.is_escalation_complete(order_id)

        # Step 2: L1 responds
        executor.record_response(
            order_id=order_id,
            level="L1",
            action_taken="confirmed",
            result="approved",
            actor="pharmacist_li",
        )

        pending = executor.get_pending_escalations(order_id)
        assert len(pending) == 2  # L2 and L3 still pending

        # Step 3: L2 responds
        executor.record_response(
            order_id=order_id,
            level="L2",
            action_taken="confirmed",
            result="approved",
            actor="chief_zhao",
        )

        pending = executor.get_pending_escalations(order_id)
        assert len(pending) == 1  # Only L3 pending

        # Step 4: L3 responds
        executor.record_response(
            order_id=order_id,
            level="L3",
            action_taken="confirmed",
            result="approved",
            actor="duty_sun",
        )

        assert executor.is_escalation_complete(order_id)
        assert len(executor.get_pending_escalations(order_id)) == 0

    def test_escalation_with_partial_response(self, executor):
        """Test escalation where some levels auto-resolve."""
        order_id = "ORD_PARTIAL_001"

        executor.execute(
            order_id=order_id,
            current_level=0,
            action="timeout",
            result="pending",
            actor="system",
        )

        # Only L1 responds and approves - maybe L2/L3 not needed
        executor.record_response(
            order_id=order_id,
            level="L1",
            action_taken="confirmed",
            result="approved_skip_others",
            actor="pharmacist_wang",
        )

        # Should still be able to check completion
        # (may not be complete if L2/L3 still pending)
        pending = executor.get_pending_escalations(order_id)
        assert len(pending) >= 2  # L2, L3 still pending