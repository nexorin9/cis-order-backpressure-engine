"""Escalation chain executor - handles multi-level escalation paths."""

import logging
from datetime import datetime
from typing import Any, Callable

logger = logging.getLogger(__name__)


class EscalationExecutor:
    """Executes escalation chain for timeout events.

    Handles L1 reviewer timeout → L2 dept medical chief → L3 medical affairs duty,
    recording trigger time, response time, and handling result at each level.
    """

    def __init__(
        self,
        escalation_config: list[dict[str, Any]],
        audit_writer: Callable | None = None,
    ):
        """Initialize the executor.

        Args:
            escalation_config: List of escalation steps from config.yaml
                Each step has: level (L1/L2/L3), role, notify (message/sms)
            audit_writer: Optional callable to write audit logs
        """
        self.escalation_config = escalation_config
        self._escalation_state: dict[str, dict[str, Any]] = {}
        self._audit_writer = audit_writer

    def execute(
        self,
        order_id: str,
        current_level: int,
        action: str,
        result: str,
        actor: str | None = None,
    ) -> list[dict[str, Any]]:
        """Execute escalation chain for an order.

        Args:
            order_id: The order identifier
            current_level: Current escalation level (1, 2, or 3)
            action: Action taken (timeout, escalated, confirmed, etc.)
            result: Result of the action (approved, rejected, pending, etc.)
            actor: The person who took action (if any)

        Returns:
            List of escalation records for each level triggered
        """
        records = []
        now = datetime.now()

        # Determine which levels to trigger
        levels_to_trigger = [
            step for step in self.escalation_config
            if self._get_level_number(step["level"]) > current_level
        ]

        for step in levels_to_trigger:
            level = step["level"]
            role = step["role"]
            notify = step.get("notify", "message")

            # Record the escalation
            record = {
                "order_id": order_id,
                "level": level,
                "role": role,
                "notify_method": notify,
                "triggered_at": now.isoformat(),
                "response_at": None,
                "action_taken": None,
                "result": "pending",
                "actor": actor,
            }

            if self._audit_writer:
                self._audit_writer(
                    event_type="escalation_triggered",
                    actor=actor or "system",
                    action="escalate",
                    result="pending",
                    order_id=order_id,
                    extra_fields={
                        "level": level,
                        "role": role,
                        "notify_method": notify,
                    },
                )

            records.append(record)
            logger.info(
                f"Escalation triggered for order {order_id}: "
                f"{level} ({role}), notify={notify}"
            )

            # Update state
            state_key = f"{order_id}:{level}"
            self._escalation_state[state_key] = record

        return records

    def record_response(
        self,
        order_id: str,
        level: str,
        action_taken: str,
        result: str,
        actor: str,
    ) -> None:
        """Record a response to an escalation.

        Args:
            order_id: The order identifier
            level: The escalation level (L1/L2/L3)
            action_taken: What action was taken (confirmed, rejected, etc.)
            result: Final result
            actor: Who responded
        """
        now = datetime.now()
        state_key = f"{order_id}:{level}"

        if state_key in self._escalation_state:
            record = self._escalation_state[state_key]
            record["response_at"] = now.isoformat()
            record["action_taken"] = action_taken
            record["result"] = result
            record["actor"] = actor

        if self._audit_writer:
            self._audit_writer(
                event_type="escalation_response",
                actor=actor,
                action=action_taken,
                result=result,
                order_id=order_id,
                extra_fields={"level": level},
            )

        logger.info(
            f"Escalation response for order {order_id} at {level}: "
            f"{action_taken} → {result} by {actor}"
        )

    def get_pending_escalations(
        self, order_id: str | None = None
    ) -> list[dict[str, Any]]:
        """Get all pending escalations.

        Args:
            order_id: Optional filter by order ID

        Returns:
            List of pending escalation records
        """
        results = []
        for key, record in self._escalation_state.items():
            if record["result"] == "pending":
                if order_id is None or key.startswith(f"{order_id}:"):
                    results.append(record)
        return results

    def is_escalation_complete(self, order_id: str) -> bool:
        """Check if all escalations for an order are complete.

        Args:
            order_id: The order identifier

        Returns:
            True if all escalations are resolved
        """
        pending = self.get_pending_escalations(order_id)
        return len(pending) == 0

    def _get_level_number(self, level: str) -> int:
        """Convert level string to number.

        Args:
            level: Level string (L1, L2, L3)

        Returns:
            Numeric level (1, 2, or 3)
        """
        level_map = {"L1": 1, "L2": 2, "L3": 3}
        return level_map.get(level, 0)