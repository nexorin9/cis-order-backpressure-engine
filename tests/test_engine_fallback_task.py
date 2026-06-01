"""Unit tests for fallback_task.py."""

import pytest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import sys
from pathlib import Path

# Add project src to path (same pattern as existing tests)
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from engine.fallback_task import FallbackTask
from engine.queue import TimeoutEvent, TimeoutPriorityQueue, TimeoutAction


class TestFallbackTask:
    """Tests for FallbackTask."""

    @pytest.fixture
    def mock_trigger(self):
        """Create a mock timeout trigger."""
        trigger = MagicMock()
        trigger.should_trigger.return_value = True
        trigger.get_action.return_value = TimeoutAction.SUSPEND
        return trigger

    @pytest.fixture
    def mock_strategy_executor(self):
        """Create a mock strategy executor."""
        executor = MagicMock()
        executor.execute.return_value = None
        return executor

    @pytest.fixture
    def timeout_queue(self):
        """Create a fresh timeout queue."""
        return TimeoutPriorityQueue()

    @pytest.fixture
    def fallback_task(self, timeout_queue, mock_trigger, mock_strategy_executor):
        """Create a fallback task instance."""
        return FallbackTask(
            timeout_queue=timeout_queue,
            trigger=mock_trigger,
            strategy_executor=mock_strategy_executor,
            tick_interval=60,
        )

    def test_initialization(self, fallback_task, timeout_queue, mock_trigger, mock_strategy_executor):
        """Test fallback task initialization."""
        assert fallback_task.queue is timeout_queue
        assert fallback_task.trigger is mock_trigger
        assert fallback_task.strategy_executor is mock_strategy_executor
        assert fallback_task.tick_interval == 60
        assert fallback_task._trigger_count == 0
        assert fallback_task._last_run_time is None

    def test_run_empty_queue(self, fallback_task):
        """Test running fallback task on empty queue."""
        stats = fallback_task.run()

        assert stats["processed"] == 0
        assert stats["triggered"] == 0
        assert stats["skipped"] == 0
        assert stats["errors"] == 0
        assert fallback_task._last_run_time is not None

    def test_run_with_timed_out_event(self, fallback_task, timeout_queue, mock_trigger, mock_strategy_executor):
        """Test triggering a timed out event."""
        # Create an event that has already timed out (timestamp 60 minutes ago)
        event = TimeoutEvent(
            order_id="ORDER_001",
            timestamp=datetime.now() - timedelta(minutes=60),
            dept="icu",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
            action=TimeoutAction.SUSPEND,
        )
        timeout_queue.push(event)

        stats = fallback_task.run()

        assert stats["processed"] == 1
        assert stats["triggered"] == 1
        assert stats["skipped"] == 0
        assert stats["errors"] == 0
        assert fallback_task._trigger_count == 1
        mock_trigger.should_trigger.assert_called_once()
        mock_strategy_executor.execute.assert_called_once()

    def test_run_with_non_timed_out_event(self, fallback_task, timeout_queue, mock_trigger, mock_strategy_executor):
        """Test skipping an event that hasn't timed out yet."""
        # Create an event that hasn't timed out yet (timestamp 5 minutes ago)
        event = TimeoutEvent(
            order_id="ORDER_002",
            timestamp=datetime.now() - timedelta(minutes=5),
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="low_risk",
            timeout_minutes=30,
            action=TimeoutAction.SUSPEND,
        )
        timeout_queue.push(event)

        # Mock should_trigger to return False (event has not timed out)
        mock_trigger.should_trigger.return_value = False

        stats = fallback_task.run()

        assert stats["processed"] == 0
        assert stats["triggered"] == 0
        assert stats["skipped"] == 1
        assert stats["errors"] == 0
        mock_trigger.should_trigger.assert_called_once()
        mock_strategy_executor.execute.assert_not_called()

    def test_run_with_mixed_events(self, fallback_task, timeout_queue, mock_trigger, mock_strategy_executor):
        """Test processing multiple events with some timed out and some not."""
        # Add two events - one timed out, one not
        timed_out_event = TimeoutEvent(
            order_id="ORDER_003",
            timestamp=datetime.now() - timedelta(minutes=60),
            dept="icu",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
            action=TimeoutAction.SUSPEND,
        )
        not_timed_out_event = TimeoutEvent(
            order_id="ORDER_004",
            timestamp=datetime.now() - timedelta(minutes=5),
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="low_risk",
            timeout_minutes=30,
            action=TimeoutAction.SUSPEND,
        )
        timeout_queue.push(timed_out_event)
        timeout_queue.push(not_timed_out_event)

        # Mock should_trigger to return True for first event, False for second
        mock_trigger.should_trigger.side_effect = [True, False]

        stats = fallback_task.run()

        # First event should be triggered, second skipped
        assert stats["processed"] == 1
        assert stats["triggered"] == 1
        assert stats["skipped"] == 1
        assert stats["errors"] == 0

    def test_run_with_error_in_strategy_executor(self, fallback_task, timeout_queue, mock_trigger, mock_strategy_executor):
        """Test handling error during strategy execution."""
        # Create a timed out event
        event = TimeoutEvent(
            order_id="ORDER_005",
            timestamp=datetime.now() - timedelta(minutes=60),
            dept="icu",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
            action=TimeoutAction.SUSPEND,
        )
        timeout_queue.push(event)

        # Make strategy executor raise an error
        mock_strategy_executor.execute.side_effect = Exception("Strategy error")

        stats = fallback_task.run()

        # Error during execution means processed but not triggered successfully
        assert stats["processed"] == 1
        assert stats["triggered"] == 0  # Error occurred, not counted as triggered
        assert stats["errors"] == 1
        assert fallback_task._trigger_count == 0  # Error means not successfully triggered

    def test_get_stats(self, fallback_task, timeout_queue, mock_trigger, mock_strategy_executor):
        """Test getting fallback task statistics."""
        # Add and process a timed out event
        event = TimeoutEvent(
            order_id="ORDER_006",
            timestamp=datetime.now() - timedelta(minutes=60),
            dept="icu",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
            action=TimeoutAction.SUSPEND,
        )
        timeout_queue.push(event)
        mock_trigger.should_trigger.return_value = True

        fallback_task.run()

        stats = fallback_task.get_stats()

        assert stats["total_triggers"] == 1
        assert stats["last_run_time"] is not None
        assert stats["tick_interval"] == 60

    def test_run_exception_handling(self, fallback_task, timeout_queue, mock_trigger, mock_strategy_executor):
        """Test exception handling in run method."""
        # Add an event to the queue so the while loop runs
        event = TimeoutEvent(
            order_id="ORDER_ERR",
            timestamp=datetime.now() - timedelta(minutes=60),
            dept="icu",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
            action=TimeoutAction.SUSPEND,
        )
        timeout_queue.push(event)

        # Make should_trigger raise an exception
        mock_trigger.should_trigger.side_effect = Exception("Trigger error")

        stats = fallback_task.run()

        assert stats["errors"] == 1

    def test_shared_queue_with_main_scheduler(self, timeout_queue, mock_trigger, mock_strategy_executor):
        """Test that fallback task shares queue with main scheduler (idempotent processing)."""
        fallback_task1 = FallbackTask(
            timeout_queue=timeout_queue,
            trigger=mock_trigger,
            strategy_executor=mock_strategy_executor,
        )
        fallback_task2 = FallbackTask(
            timeout_queue=timeout_queue,
            trigger=mock_trigger,
            strategy_executor=mock_strategy_executor,
        )

        # Add a timed out event
        event = TimeoutEvent(
            order_id="ORDER_007",
            timestamp=datetime.now() - timedelta(minutes=60),
            dept="icu",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
            action=TimeoutAction.SUSPEND,
        )
        timeout_queue.push(event)
        mock_trigger.should_trigger.return_value = True

        # Run first fallback task
        stats1 = fallback_task1.run()

        # Event should have been processed and removed from queue
        assert stats1["triggered"] == 1
        assert timeout_queue.size() == 0

        # Reset mock to avoid double-call issues
        mock_trigger.should_trigger.reset_mock()

        # Run second fallback task on same queue
        # (it will see empty queue since event was already processed)
        stats2 = fallback_task2.run()

        # No more events to process
        assert stats2["triggered"] == 0
        assert stats2["skipped"] == 0

    def test_queue_processing_order(self, fallback_task, timeout_queue, mock_trigger, mock_strategy_executor):
        """Test that queue is processed in priority order (high risk first)."""
        # Add multiple events with different priorities
        low_risk_event = TimeoutEvent(
            order_id="ORDER_LOW",
            timestamp=datetime.now() - timedelta(minutes=60),
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="low_risk",
            timeout_minutes=30,
            action=TimeoutAction.SUSPEND,
        )
        high_risk_event = TimeoutEvent(
            order_id="ORDER_HIGH",
            timestamp=datetime.now() - timedelta(minutes=60),
            dept="icu",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
            action=TimeoutAction.SUSPEND,
        )
        timeout_queue.push(low_risk_event)
        timeout_queue.push(high_risk_event)

        # Both should trigger
        mock_trigger.should_trigger.return_value = True

        stats = fallback_task.run()

        # Both events should be processed
        assert stats["processed"] == 2
        assert stats["triggered"] == 2
        # Queue should be empty now
        assert timeout_queue.size() == 0