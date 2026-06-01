"""Unit tests for engine/strategy.py."""

import pytest
from datetime import datetime, timedelta
from unittest.mock import MagicMock

import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from engine.strategy import StrategyExecutor, EngineCore
from engine.trigger import TimeoutTrigger
from engine.queue import TimeoutEvent, TimeoutAction


class TestStrategyExecutor:
    """Tests for StrategyExecutor class."""

    def test_init(self):
        """Test executor initialization."""
        config = {"defaults": {"timeout_minutes": 30}}
        trigger = TimeoutTrigger(config)
        executor = StrategyExecutor(trigger)

        assert executor.trigger is trigger
        assert executor.strategy_mode == "auto"
        assert "pass" in executor._action_handlers
        assert "suspend" in executor._action_handlers
        assert "block" in executor._action_handlers

    def test_execute_pass_action(self):
        """Test executing a PASS action."""
        config = {
            "strategy_actions": {
                "pass_action": {
                    "allowed_depts": ["outpatient"],
                    "action": "pass",
                }
            },
            "department_overrides": {
                "outpatient": {
                    "timeout_minutes": 30,
                    "action": "pass",
                }
            },
        }
        trigger = TimeoutTrigger(config)
        executor = StrategyExecutor(trigger)

        event = TimeoutEvent(
            order_id="order001",
            timestamp=datetime.now() - timedelta(minutes=35),
            dept="outpatient",
            drug_category="antibiotics",
            risk_level="low_risk",
            timeout_minutes=30,
        )

        result = executor.execute(event)
        assert result["action"] == "pass"
        assert result["success"]

    def test_execute_suspend_action(self):
        """Test executing a SUSPEND action."""
        config = {
            "department_overrides": {
                "internal_medicine": {
                    "timeout_minutes": 30,
                }
            },
        }
        trigger = TimeoutTrigger(config)
        executor = StrategyExecutor(trigger)

        event = TimeoutEvent(
            order_id="order001",
            timestamp=datetime.now() - timedelta(minutes=35),
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
        )

        result = executor.execute(event)
        assert result["action"] == "suspend"
        assert result["success"]

    def test_execute_dry_run_mode(self):
        """Test dry run mode."""
        config = {"defaults": {"timeout_minutes": 30}}
        trigger = TimeoutTrigger(config)
        executor = StrategyExecutor(trigger, strategy_mode="dry_run")

        event = TimeoutEvent(
            order_id="order001",
            timestamp=datetime.now() - timedelta(minutes=35),
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
        )

        result = executor.execute(event)
        assert result["success"]
        assert result.get("dry_run") is True

    def test_execute_with_audit_writer(self):
        """Test execution with audit writer."""
        config = {"defaults": {"timeout_minutes": 30}}
        trigger = TimeoutTrigger(config)

        audit_entries = []
        def audit_writer(entry):
            audit_entries.append(entry)

        executor = StrategyExecutor(trigger, audit_writer=audit_writer)

        event = TimeoutEvent(
            order_id="order001",
            timestamp=datetime.now() - timedelta(minutes=35),
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
        )

        result = executor.execute(event)
        assert result["success"]
        assert len(audit_entries) == 1
        assert audit_entries[0]["event_type"] == "strategy_executed"


class TestEngineCore:
    """Tests for EngineCore class."""

    def test_init(self):
        """Test engine core initialization."""
        config = {"defaults": {"timeout_minutes": 30}}
        trigger = TimeoutTrigger(config)
        executor = StrategyExecutor(trigger)
        core = EngineCore(trigger, executor)

        assert core.trigger is trigger
        assert core.executor is executor

    def test_process_event_should_trigger(self):
        """Test processing an event that should trigger."""
        config = {
            "defaults": {
                "timeout_minutes": 30,
                "escalation_chain": [
                    {"level": "L1", "role": "pharmacist", "notify": True},
                ],
            },
        }
        trigger = TimeoutTrigger(config)
        executor = StrategyExecutor(trigger)
        core = EngineCore(trigger, executor)

        event = TimeoutEvent(
            order_id="order001",
            timestamp=datetime.now() - timedelta(minutes=35),
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
        )

        results = core.process_event(event)
        assert results["should_trigger"]
        assert results["action"] is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])