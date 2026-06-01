"""Timeout event trigger - decides which action to execute based on config."""

import logging
from datetime import datetime
from typing import Any

from .queue import TimeoutEvent, TimeoutAction

logger = logging.getLogger(__name__)


class TimeoutTrigger:
    """Triggers actions based on timeout configuration.

    Determines whether to execute PASS, SUSPEND, or BLOCK action
    based on configuration (department × drug category × risk level).
    """

    def __init__(self, config: dict[str, Any]):
        """Initialize the trigger.

        Args:
            config: The full configuration dict from config.yaml
        """
        self.config = config
        self._action_cache: dict[str, str] = {}

    def should_trigger(self, event: TimeoutEvent) -> bool:
        """Check if this event should trigger a timeout action.

        Args:
            event: The timeout event to check

        Returns:
            True if trigger should fire
        """
        # Check if the event is already past its timeout
        now = datetime.now()
        elapsed = (now - event.timestamp).total_seconds() / 60
        return elapsed >= event.timeout_minutes

    def get_action(self, event: TimeoutEvent) -> TimeoutAction:
        """Determine which action to take for this event.

        Args:
            event: The timeout event

        Returns:
            The action to take (pass, suspend, block)
        """
        cache_key = f"{event.dept}:{event.drug_category}:{event.risk_level}"
        if cache_key in self._action_cache:
            return TimeoutAction(self._action_cache[cache_key])

        # Look up the configuration
        action = self._resolve_action(event)

        # Cache it for performance
        self._action_cache[cache_key] = action.value

        logger.info(
            f"Action for order {event.order_id}: "
            f"dept={event.dept}, drug={event.drug_category}, "
            f"risk={event.risk_level} → {action.value}"
        )
        return action

    def _resolve_action(self, event: TimeoutEvent) -> TimeoutAction:
        """Resolve the action from configuration.

        Looks up the department × drug × risk override chain.
        """
        # Priority: risk_level_overrides > drug_category_overrides > department_overrides > defaults

        # Check risk level overrides
        risk_overrides = self.config.get("risk_level_overrides", {})
        risk_key = event.risk_level  # e.g., "high_risk" matches config key "high_risk"
        if risk_key in risk_overrides:
            override = risk_overrides[risk_key]
            return self._action_from_override(override, event)

        # Check drug category overrides
        drug_overrides = self.config.get("drug_category_overrides", {})
        if event.drug_category in drug_overrides:
            override = drug_overrides[event.drug_category]
            return self._action_from_override(override, event)

        # Check department overrides
        dept_overrides = self.config.get("department_overrides", {})
        if event.dept in dept_overrides:
            override = dept_overrides[event.dept]
            return self._action_from_override(override, event)

        # Fall back to defaults
        defaults = self.config.get("defaults", {})
        return self._action_from_override(defaults, event)

    def _action_from_override(
        self, override: dict[str, Any], event: TimeoutEvent
    ) -> TimeoutAction:
        """Determine action from an override configuration.

        Checks strategy_actions for a matching action based on department.
        """
        # First check strategy_actions for department-specific action
        strategy_actions = self.config.get("strategy_actions", {})
        for action_name, action_config in strategy_actions.items():
            allowed_depts = action_config.get("allowed_depts", [])
            if event.dept in allowed_depts:
                action_str = action_config.get("action", "suspend")
                return TimeoutAction(action_str)

        # Otherwise use the action from the override itself (if present)
        action_str = override.get("action")
        if action_str:
            return TimeoutAction(action_str)

        # Default to suspend
        return TimeoutAction.SUSPEND

    def get_escalation_chain(self, event: TimeoutEvent) -> list[dict[str, Any]]:
        """Get the escalation chain for this event.

        Args:
            event: The timeout event

        Returns:
            List of escalation steps with level, role, notify
        """
        # Similar lookup priority as _resolve_action
        chain = []

        # Check department overrides first
        dept_overrides = self.config.get("department_overrides", {})
        if event.dept in dept_overrides:
            chain = dept_overrides[event.dept].get("escalation_chain", [])

        # Check drug category overrides
        drug_overrides = self.config.get("drug_category_overrides", {})
        if event.drug_category in drug_overrides:
            chain = drug_overrides[event.drug_category].get("escalation_chain", chain)

        # Check risk level overrides
        risk_overrides = self.config.get("risk_level_overrides", {})
        risk_key = event.risk_level  # e.g., "high_risk" matches config key "high_risk"
        if risk_key in risk_overrides:
            chain = risk_overrides[risk_key].get("escalation_chain", chain)

        # Fall back to defaults
        if not chain:
            chain = self.config.get("defaults", {}).get("escalation_chain", [])

        return chain

    def get_timeout_minutes(self, event: TimeoutEvent) -> int:
        """Get the timeout minutes for this event from config.

        Args:
            event: The timeout event

        Returns:
            Timeout in minutes
        """
        # Check department overrides first
        dept_overrides = self.config.get("department_overrides", {})
        if event.dept in dept_overrides:
            return dept_overrides[event.dept].get("timeout_minutes", 30)

        # Check drug category overrides
        drug_overrides = self.config.get("drug_category_overrides", {})
        if event.drug_category in drug_overrides:
            return drug_overrides[event.drug_category].get("timeout_minutes", 30)

        # Check risk level overrides
        risk_overrides = self.config.get("risk_level_overrides", {})
        risk_key = event.risk_level  # e.g., "high_risk" matches config key "high_risk"
        if risk_key in risk_overrides:
            return risk_overrides[risk_key].get("timeout_minutes", 30)

        # Fall back to defaults
        return self.config.get("defaults", {}).get("timeout_minutes", 30)