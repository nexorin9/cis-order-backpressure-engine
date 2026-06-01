"""Unit tests for engine/queue.py."""

import pytest
from datetime import datetime, timedelta

import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from engine.queue import (
    TimeoutEvent,
    TimeoutAction,
    TimeoutPriorityQueue,
    create_timeout_event,
)


class TestTimeoutEvent:
    """Tests for TimeoutEvent dataclass."""

    def test_init_basic(self):
        """Test basic initialization."""
        now = datetime.now()
        event = TimeoutEvent(
            order_id="order001",
            timestamp=now,
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
        )

        assert event.order_id == "order001"
        assert event.dept == "internal_medicine"
        assert event.drug_category == "antibiotics"
        assert event.risk_level == "high_risk"
        assert event.timeout_minutes == 30
        assert event.action == TimeoutAction.SUSPEND
        assert not event.escalated

    def test_priority_scoring(self):
        """Test priority scoring based on risk level."""
        now = datetime.now()

        high_risk = TimeoutEvent(
            order_id="order1",
            timestamp=now,
            dept="icu",
            drug_category="chemotherapy",
            risk_level="high_risk",
            timeout_minutes=5,
        )

        low_risk = TimeoutEvent(
            order_id="order2",
            timestamp=now,
            dept="outpatient",
            drug_category="antibiotics",
            risk_level="low_risk",
            timeout_minutes=30,
        )

        # High risk should have higher priority score
        assert high_risk.priority_score > low_risk.priority_score

    def test_lt_comparison(self):
        """Test less-than comparison for heap ordering."""
        now = datetime.now()

        event1 = TimeoutEvent(
            order_id="order1",
            timestamp=now,
            dept="icu",
            drug_category="chemotherapy",
            risk_level="high_risk",
            timeout_minutes=5,
        )

        event2 = TimeoutEvent(
            order_id="order2",
            timestamp=now - timedelta(hours=1),
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="low_risk",
            timeout_minutes=30,
        )

        # event1 should come before event2 (higher priority)
        assert event1 < event2


class TestTimeoutPriorityQueue:
    """Tests for TimeoutPriorityQueue class."""

    def test_init(self):
        """Test queue initialization."""
        queue = TimeoutPriorityQueue()
        assert queue.is_empty()
        assert queue.size() == 0

    def test_push_pop(self):
        """Test push and pop operations."""
        queue = TimeoutPriorityQueue()
        now = datetime.now()

        event1 = TimeoutEvent(
            order_id="order001",
            timestamp=now,
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
        )
        event2 = TimeoutEvent(
            order_id="order002",
            timestamp=now,
            dept="icu",
            drug_category="chemotherapy",
            risk_level="high_risk",
            timeout_minutes=5,
        )

        queue.push(event1)
        queue.push(event2)

        assert queue.size() == 2
        assert not queue.is_empty()

        # Pop returns highest priority first (icu with chemotherapy)
        popped = queue.pop()
        assert popped.order_id == "order002"

    def test_peek(self):
        """Test peek operation."""
        queue = TimeoutPriorityQueue()
        now = datetime.now()

        event = TimeoutEvent(
            order_id="order001",
            timestamp=now,
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
        )
        queue.push(event)

        peeked = queue.peek()
        assert peeked.order_id == "order001"
        assert queue.size() == 1  # Size unchanged

    def test_remove(self):
        """Test remove operation."""
        queue = TimeoutPriorityQueue()
        now = datetime.now()

        event = TimeoutEvent(
            order_id="order001",
            timestamp=now,
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
        )
        queue.push(event)

        assert queue.size() == 1
        assert queue.remove("order001")
        assert queue.size() == 0

    def test_remove_nonexistent(self):
        """Test removing nonexistent order."""
        queue = TimeoutPriorityQueue()
        assert not queue.remove("nonexistent")

    def test_get_by_order(self):
        """Test get_by_order operation."""
        queue = TimeoutPriorityQueue()
        now = datetime.now()

        event = TimeoutEvent(
            order_id="order001",
            timestamp=now,
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
        )
        queue.push(event)

        retrieved = queue.get_by_order("order001")
        assert retrieved is not None
        assert retrieved.order_id == "order001"

    def test_get_pending(self):
        """Test get_pending operation."""
        queue = TimeoutPriorityQueue()
        now = datetime.now()

        event1 = TimeoutEvent(
            order_id="order001",
            timestamp=now,
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
        )
        event2 = TimeoutEvent(
            order_id="order002",
            timestamp=now,
            dept="icu",
            drug_category="chemotherapy",
            risk_level="high_risk",
            timeout_minutes=5,
        )

        queue.push(event1)
        queue.push(event2)

        pending = queue.get_pending()
        assert len(pending) == 2

    def test_clear(self):
        """Test clear operation."""
        queue = TimeoutPriorityQueue()
        now = datetime.now()

        event = TimeoutEvent(
            order_id="order001",
            timestamp=now,
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
        )
        queue.push(event)

        queue.clear()
        assert queue.is_empty()
        assert queue.size() == 0


class TestFactoryFunction:
    """Tests for create_timeout_event factory function."""

    def test_create_timeout_event(self):
        """Test factory function."""
        now = datetime.now()
        event = create_timeout_event(
            order_id="order001",
            timestamp=now,
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
            action=TimeoutAction.BLOCK,
        )

        assert event.order_id == "order001"
        assert event.action == TimeoutAction.BLOCK


if __name__ == "__main__":
    pytest.main([__file__, "-v"])