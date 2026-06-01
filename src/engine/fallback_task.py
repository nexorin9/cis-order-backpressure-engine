"""Fallback task - runs every minute to ensure no timeout events are missed.

When the main scheduler dies or is overwhelmed, this task provides a safety net
by polling the timeout queue and triggering any events that have exceeded their timeout.
"""

import logging
from datetime import datetime
from typing import Any

from engine.queue import TimeoutPriorityQueue, TimeoutEvent, TimeoutAction
from engine.trigger import TimeoutTrigger
from engine.strategy import StrategyExecutor

logger = logging.getLogger(__name__)


class FallbackTask:
    """Fallback task that runs every minute to process timeout queue.

    This provides a safety net when the main scheduler is down or overwhelmed.
    It shares the same timeout queue with the main scheduler to ensure idempotent processing.
    """

    def __init__(
        self,
        timeout_queue: TimeoutPriorityQueue,
        trigger: TimeoutTrigger,
        strategy_executor: StrategyExecutor,
        tick_interval: int = 60,
    ):
        """Initialize the fallback task.

        Args:
            timeout_queue: Shared timeout priority queue (shared with main scheduler)
            trigger: The timeout trigger instance
            strategy_executor: The strategy executor for handling events
            tick_interval: Interval in seconds (default 60)
        """
        self.queue = timeout_queue
        self.trigger = trigger
        self.strategy_executor = strategy_executor
        self.tick_interval = tick_interval
        self._trigger_count = 0
        self._last_run_time: datetime | None = None

    def run(self) -> dict[str, Any]:
        """Run one tick of the fallback task.

        Returns:
            Dict with processing stats
        """
        stats = {
            "tick_time": datetime.now().isoformat(),
            "queue_size": self.queue.size(),
            "processed": 0,
            "triggered": 0,
            "skipped": 0,
            "errors": 0,
        }
        self._last_run_time = datetime.now()

        try:
            # Process all events in the queue
            while not self.queue.is_empty():
                event = self.queue.peek()
                if event is None:
                    break

                # Check if this event has timed out
                if self.trigger.should_trigger(event):
                    # Pop the event from queue (remove it)
                    popped_event = self.queue.pop()
                    if popped_event is None:
                        continue

                    try:
                        # Trigger the timeout event
                        self.trigger.get_action(popped_event)
                        self.strategy_executor.execute(
                            event=popped_event,
                            action=self.trigger.get_action(popped_event),
                            dry_run=False,
                        )
                        self._trigger_count += 1
                        stats["triggered"] += 1
                    except Exception as e:
                        logger.error(
                            f"Error triggering event {popped_event.order_id}: {e}"
                        )
                        stats["errors"] += 1
                    stats["processed"] += 1
                else:
                    # Event has not timed out yet, skip
                    stats["skipped"] += 1
                    break  # Since queue is sorted by priority, if front is not timed out, no later ones are

        except Exception as e:
            logger.error(f"Fallback task error: {e}")
            stats["errors"] += 1

        logger.info(
            f"Fallback task executed: processed={stats['processed']}, "
            f"triggered={stats['triggered']}, skipped={stats['skipped']}, "
            f"errors={stats['errors']}, queue_size={stats['queue_size']}"
        )

        return stats

    def get_stats(self) -> dict[str, Any]:
        """Get fallback task statistics.

        Returns:
            Dict with stats including trigger count and last run time
        """
        return {
            "total_triggers": self._trigger_count,
            "last_run_time": (
                self._last_run_time.isoformat() if self._last_run_time else None
            ),
            "tick_interval": self.tick_interval,
        }