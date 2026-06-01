"""Strategy execution engine - reads policy config, executes actions, writes audit logs."""

import logging
from datetime import datetime
from typing import Any, Callable

from .queue import TimeoutEvent, TimeoutAction
from .trigger import TimeoutTrigger

logger = logging.getLogger(__name__)


class StrategyExecutor:
    """Executes timeout strategies based on policy configuration.

    Reads policy config to determine action (pass/suspend/block),
    executes the action, and writes to audit log.
    """

    def __init__(
        self,
        trigger: TimeoutTrigger,
        audit_writer: Callable | None = None,
        strategy_mode: str = "auto",
    ):
        """Initialize strategy executor.

        Args:
            trigger: The TimeoutTrigger instance
            audit_writer: Optional callable to write audit logs
            strategy_mode: "auto" or "dry_run"
        """
        self.trigger = trigger
        self.audit_writer = audit_writer
        self.strategy_mode = strategy_mode
        self._action_handlers: dict[str, Callable] = {}
        self._register_default_handlers()

    def _register_default_handlers(self) -> None:
        """Register default action handlers."""
        self._action_handlers = {
            "pass": self._handle_pass,
            "suspend": self._handle_suspend,
            "block": self._handle_block,
        }

    def register_action_handler(self, action: str, handler: Callable) -> None:
        """Register a custom handler for an action.

        Args:
            action: Action name (pass, suspend, block)
            handler: Callable that takes the TimeoutEvent
        """
        self._action_handlers[action] = handler

    def execute(self, event: TimeoutEvent) -> dict[str, Any]:
        """Execute the appropriate action for a timeout event.

        Args:
            event: The timeout event to process

        Returns:
            Dict with execution result
        """
        result = {
            "order_id": event.order_id,
            "timestamp": datetime.now().isoformat(),
            "action": None,
            "success": False,
            "error": None,
        }

        try:
            # Get the action from trigger
            action = self.trigger.get_action(event)
            result["action"] = action.value

            logger.info(
                f"Executing strategy for order {event.order_id}: "
                f"action={action.value}, mode={self.strategy_mode}"
            )

            # In dry_run mode, don't actually execute
            if self.strategy_mode == "dry_run":
                result["success"] = True
                result["dry_run"] = True
                self._write_audit(event, action, {"dry_run": True})
                return result

            # Execute the handler
            handler = self._action_handlers.get(action.value)
            if handler:
                handler(event)
                result["success"] = True
            else:
                result["error"] = f"No handler for action: {action.value}"

            # Write audit log
            self._write_audit(event, action, result)

        except Exception as e:
            logger.error(f"Strategy execution error for order {event.order_id}: {e}")
            result["error"] = str(e)

        return result

    def _handle_pass(self, event: TimeoutEvent) -> None:
        """Handle PASS action - allow order to proceed."""
        logger.info(f"PASS action for order {event.order_id}")
        # In a real implementation, this might send a message to allow the order through
        # or update the order status in the system

    def _handle_suspend(self, event: TimeoutEvent) -> None:
        """Handle SUSPEND action - mark for pharmacist review."""
        logger.warning(f"SUSPEND action for order {event.order_id} - requires review")
        # In a real implementation, this might:
        # 1. Mark the order as suspended in the system
        # 2. Send a notification to the pharmacist queue
        # 3. Update the order status to pending_review

    def _handle_block(self, event: TimeoutEvent) -> None:
        """Handle BLOCK action - prevent order from proceeding."""
        logger.error(f"BLOCK action for order {event.order_id} - order blocked")
        # In a real implementation, this might:
        # 1. Mark the order as blocked in the system
        # 2. Send an immediate alert to supervisors
        # 3. Trigger escalation chain immediately

    def _write_audit(
        self, event: TimeoutEvent, action: TimeoutAction, result: dict[str, Any]
    ) -> None:
        """Write an audit log entry.

        Args:
            event: The timeout event
            action: The action that was taken
            result: The execution result
        """
        if self.audit_writer is None:
            return

        audit_entry = {
            "event_type": "strategy_executed",
            "order_id": event.order_id,
            "timestamp": datetime.now().isoformat(),
            "action": action.value,
            "dept": event.dept,
            "drug_category": event.drug_category,
            "risk_level": event.risk_level,
            "result": result,
            "actor": "system",
        }

        try:
            self.audit_writer(audit_entry)
        except Exception as e:
            logger.error(f"Failed to write audit log: {e}")


class EngineCore:
    """Core engine that coordinates trigger and strategy execution."""

    def __init__(
        self,
        trigger: TimeoutTrigger,
        executor: StrategyExecutor,
        escalation_engine: Any = None,
    ):
        """Initialize engine core.

        Args:
            trigger: The TimeoutTrigger instance
            executor: The StrategyExecutor instance
            escalation_engine: Optional escalation engine
        """
        self.trigger = trigger
        self.executor = executor
        self.escalation_engine = escalation_engine

    def process_event(self, event: TimeoutEvent) -> dict[str, Any]:
        """Process a timeout event through the full pipeline.

        Args:
            event: The timeout event to process

        Returns:
            Dict with processing results
        """
        results = {
            "order_id": event.order_id,
            "should_trigger": False,
            "action": None,
            "escalation_triggered": False,
            "errors": [],
        }

        try:
            # Step 1: Check if should trigger
            results["should_trigger"] = self.trigger.should_trigger(event)

            if results["should_trigger"]:
                # Step 2: Get action and execute
                action = self.trigger.get_action(event)
                results["action"] = action.value

                execution_result = self.executor.execute(event)
                results["execution"] = execution_result

                # Step 3: Check if escalation is needed
                if self.escalation_engine and action in (
                    TimeoutAction.SUSPEND,
                    TimeoutAction.BLOCK,
                ):
                    escalation_chain = self.trigger.get_escalation_chain(event)
                    if escalation_chain:
                        self.escalation_engine.trigger(event, escalation_chain)
                        results["escalation_triggered"] = True

        except Exception as e:
            logger.error(f"Error processing event {event.order_id}: {e}")
            results["errors"].append(str(e))

        return results