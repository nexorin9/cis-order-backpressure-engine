"""Unit tests for engine/scheduler.py."""

import pytest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from engine.scheduler import Scheduler, BaselineTask
from engine.queue import TimeoutEvent, TimeoutPriorityQueue, TimeoutAction


class TestScheduler:
    """Tests for Scheduler class."""

    def test_init(self):
        """Test scheduler initialization."""
        scheduler = Scheduler()
        assert not scheduler.is_running()
        assert len(scheduler._jobs) == 0

    def test_start_stop(self):
        """Test scheduler start and stop."""
        scheduler = Scheduler()
        scheduler.start()
        assert scheduler.is_running()
        scheduler.stop()
        assert not scheduler.is_running()

    def test_add_interval_job(self):
        """Test adding an interval job."""
        scheduler = Scheduler()
        scheduler.start()

        def dummy_func():
            return "test"

        job_id = scheduler.add_timeout_check_job(dummy_func, tick_interval=60)
        assert job_id.startswith("timeout_check_")
        assert job_id in scheduler._jobs

        scheduler.stop()

    def test_add_cron_job(self):
        """Test adding a cron job."""
        scheduler = Scheduler()
        scheduler.start()

        def dummy_func():
            return "test"

        job_id = scheduler.add_timeout_check_job(
            dummy_func,
            tick_interval=60,
            trigger="cron",
            minute="*",
        )
        assert job_id in scheduler._jobs

        scheduler.stop()

    def test_remove_job(self):
        """Test removing a job."""
        scheduler = Scheduler()
        scheduler.start()

        def dummy_func():
            return "test"

        job_id = scheduler.add_timeout_check_job(dummy_func, tick_interval=60)
        assert scheduler.remove_job(job_id)
        assert job_id not in scheduler._jobs

        scheduler.stop()

    def test_remove_nonexistent_job(self):
        """Test removing a job that doesn't exist."""
        scheduler = Scheduler()
        assert not scheduler.remove_job("nonexistent")


class TestBaselineTask:
    """Tests for BaselineTask class."""

    def test_init(self):
        """Test baseline task initialization."""
        queue = TimeoutPriorityQueue()
        mock_engine = MagicMock()
        task = BaselineTask(queue, mock_engine, tick_interval=60)

        assert task.queue is queue
        assert task.engine is mock_engine
        assert task.tick_interval == 60

    def test_run_empty_queue(self):
        """Test running baseline task with empty queue."""
        queue = TimeoutPriorityQueue()
        mock_engine = MagicMock()
        task = BaselineTask(queue, mock_engine)

        stats = task.run()

        assert stats["processed"] == 0
        assert stats["triggered"] == 0
        assert stats["errors"] == 0

    def test_run_with_events(self):
        """Test running baseline task with events in queue."""
        queue = TimeoutPriorityQueue()

        # Create test events
        now = datetime.now()
        event1 = TimeoutEvent(
            order_id="order001",
            timestamp=now - timedelta(minutes=35),
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
        )
        event2 = TimeoutEvent(
            order_id="order002",
            timestamp=now - timedelta(minutes=10),
            dept="icu",
            drug_category="blood_products",
            risk_level="medium_risk",
            timeout_minutes=5,
        )

        queue.push(event1)
        queue.push(event2)

        # Mock engine
        mock_engine = MagicMock()
        mock_trigger = MagicMock()
        mock_trigger.should_trigger.return_value = True
        mock_trigger.get_action.return_value = TimeoutAction.SUSPEND
        mock_engine.trigger = MagicMock()

        task = BaselineTask(queue, mock_engine)
        stats = task.run()

        assert stats["processed"] == 2
        assert stats["triggered"] == 2
        assert stats["errors"] == 0

    def test_run_with_errors(self):
        """Test running baseline task with errors."""
        queue = TimeoutPriorityQueue()

        now = datetime.now()
        event = TimeoutEvent(
            order_id="order001",
            timestamp=now - timedelta(minutes=35),
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
        )
        queue.push(event)

        # Mock engine that raises an error
        mock_engine = MagicMock()
        mock_engine.trigger = MagicMock(side_effect=Exception("Test error"))

        task = BaselineTask(queue, mock_engine)
        stats = task.run()

        assert stats["errors"] == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])