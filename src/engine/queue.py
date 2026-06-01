"""Timeout priority queue based on department × drug × risk level."""

import heapq
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class TimeoutAction(Enum):
    """Action to take when timeout occurs."""
    PASS = "pass"
    SUSPEND = "suspend"
    BLOCK = "block"


@dataclass
class TimeoutEvent:
    """Represents a timeout event in the queue."""
    order_id: str
    timestamp: datetime
    dept: str
    drug_category: str
    risk_level: str
    timeout_minutes: int
    action: TimeoutAction = TimeoutAction.SUSPEND
    escalated: bool = False
    priority_score: float = field(init=False)

    def __post_init__(self):
        # Higher score = higher priority (heap is min-heap, so we negate)
        # Risk level weights: high=3, medium=2, low=1
        risk_weights = {"high_risk": 3, "medium_risk": 2, "low_risk": 1, "unknown": 0}
        risk_weight = risk_weights.get(self.risk_level, 0)

        # Urgency = risk_weight * 1000 + (60 / timeout_minutes if timeout_minutes > 0 else 0)
        urgency = (60 / self.timeout_minutes) if self.timeout_minutes > 0 else 0
        self.priority_score = risk_weight * 1000 + urgency

    def __lt__(self, other: "TimeoutEvent") -> bool:
        # Min-heap: lower score = higher priority (negate for max behavior)
        if self.priority_score != other.priority_score:
            return self.priority_score > other.priority_score  # Higher priority first
        return self.timestamp < other.timestamp  # Earlier first


class TimeoutPriorityQueue:
    """Priority queue for timeout events, grouped by dept × drug × risk."""

    def __init__(self):
        self._queue: list[TimeoutEvent] = []
        self._order_map: dict[str, TimeoutEvent] = {}  # For quick lookup/update
        self._removed: set[str] = set()  # Lazy removal set

    def _clean_queue(self) -> None:
        """Remove lazily-marked items from heap."""
        while self._queue and self._queue[0].order_id in self._removed:
            removed_id = self._queue[0].order_id
            heapq.heappop(self._queue)
            self._order_map.pop(removed_id, None)
            self._removed.discard(removed_id)

    def push(self, event: TimeoutEvent) -> None:
        """Add an event to the queue."""
        heapq.heappush(self._queue, event)
        self._order_map[event.order_id] = event

    def peek(self) -> TimeoutEvent | None:
        """Return the highest priority event without removing it."""
        self._clean_queue()
        if not self._queue:
            return None
        return self._queue[0]

    def pop(self) -> TimeoutEvent | None:
        """Remove and return the highest priority event."""
        self._clean_queue()
        if not self._queue:
            return None
        event = heapq.heappop(self._queue)
        self._order_map.pop(event.order_id, None)
        return event

    def remove(self, order_id: str) -> bool:
        """Remove a specific order from the queue by order_id."""
        if order_id not in self._order_map:
            return False
        # Lazy removal: mark as removed, clean on next pop/peek
        self._removed.add(order_id)
        self._order_map.pop(order_id, None)
        return True

    def get_by_order(self, order_id: str) -> TimeoutEvent | None:
        """Get an event by order_id."""
        return self._order_map.get(order_id)

    def get_pending(self) -> list[TimeoutEvent]:
        """Get all pending events (not yet processed)."""
        return list(self._order_map.values())

    def size(self) -> int:
        """Return the number of events in the queue."""
        self._clean_queue()
        return len(self._queue)

    def is_empty(self) -> bool:
        """Check if queue is empty."""
        self._clean_queue()
        return len(self._queue) == 0

    def clear(self) -> None:
        """Clear all events from the queue."""
        self._queue.clear()
        self._order_map.clear()
        self._removed.clear()


def create_timeout_event(
    order_id: str,
    timestamp: datetime,
    dept: str,
    drug_category: str,
    risk_level: str,
    timeout_minutes: int,
    action: TimeoutAction = TimeoutAction.SUSPEND,
) -> TimeoutEvent:
    """Factory function to create a timeout event."""
    return TimeoutEvent(
        order_id=order_id,
        timestamp=timestamp,
        dept=dept,
        drug_category=drug_category,
        risk_level=risk_level,
        timeout_minutes=timeout_minutes,
        action=action,
    )