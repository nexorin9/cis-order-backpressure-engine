"""Unit tests for engine/trigger.py."""

import pytest
from datetime import datetime, timedelta

import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from engine.trigger import TimeoutTrigger
from engine.queue import TimeoutEvent, TimeoutAction


class TestTimeoutTrigger:
    """Tests for TimeoutTrigger class."""

    def test_init(self):
        """Test trigger initialization."""
        config = {"defaults": {"timeout_minutes": 30}}
        trigger = TimeoutTrigger(config)
        assert trigger.config == config

    def test_should_trigger(self):
        """Test should_trigger method."""
        config = {"defaults": {"timeout_minutes": 30}}
        trigger = TimeoutTrigger(config)

        # Event that has passed its timeout
        past_event = TimeoutEvent(
            order_id="order001",
            timestamp=datetime.now() - timedelta(minutes=35),
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
        )
        assert trigger.should_trigger(past_event)

        # Event that hasn't passed its timeout
        recent_event = TimeoutEvent(
            order_id="order002",
            timestamp=datetime.now() - timedelta(minutes=5),
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=30,
        )
        assert not trigger.should_trigger(recent_event)

    def test_get_action_from_dept_override(self):
        """Test getting action from department override."""
        config = {
            "department_overrides": {
                "icu": {
                    "timeout_minutes": 5,
                    "escalation_chain": [],
                    "action": "block",
                }
            },
        }
        trigger = TimeoutTrigger(config)

        event = TimeoutEvent(
            order_id="order001",
            timestamp=datetime.now() - timedelta(minutes=10),
            dept="icu",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=5,
        )

        action = trigger.get_action(event)
        assert action == TimeoutAction.BLOCK

    def test_get_action_from_drug_override(self):
        """Test getting action from drug category override."""
        config = {
            "drug_category_overrides": {
                "chemotherapy": {
                    "timeout_minutes": 5,
                    "action": "block",
                }
            },
        }
        trigger = TimeoutTrigger(config)

        event = TimeoutEvent(
            order_id="order001",
            timestamp=datetime.now() - timedelta(minutes=10),
            dept="internal_medicine",
            drug_category="chemotherapy",
            risk_level="medium_risk",
            timeout_minutes=5,
        )

        action = trigger.get_action(event)
        assert action == TimeoutAction.BLOCK

    def test_get_action_from_risk_override(self):
        """Test getting action from risk level override."""
        config = {
            "risk_level_overrides": {
                "high_risk": {
                    "timeout_minutes": 10,
                    "action": "block",
                }
            },
        }
        trigger = TimeoutTrigger(config)

        event = TimeoutEvent(
            order_id="order001",
            timestamp=datetime.now() - timedelta(minutes=15),
            dept="internal_medicine",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=10,
        )

        action = trigger.get_action(event)
        assert action == TimeoutAction.BLOCK

    def test_get_action_from_defaults(self):
        """Test getting action from defaults."""
        config = {
            "defaults": {
                "timeout_minutes": 30,
                "action": "suspend",
            },
        }
        trigger = TimeoutTrigger(config)

        event = TimeoutEvent(
            order_id="order001",
            timestamp=datetime.now() - timedelta(minutes=35),
            dept="unknown_dept",
            drug_category="unknown_drug",
            risk_level="unknown_risk",
            timeout_minutes=30,
        )

        action = trigger.get_action(event)
        assert action == TimeoutAction.SUSPEND

    def test_get_escalation_chain(self):
        """Test getting escalation chain."""
        config = {
            "department_overrides": {
                "icu": {
                    "timeout_minutes": 5,
                    "escalation_chain": [
                        {"level": "L1", "role": "pharmacist"},
                        {"level": "L2", "role": "dept_chief"},
                    ],
                }
            },
        }
        trigger = TimeoutTrigger(config)

        event = TimeoutEvent(
            order_id="order001",
            timestamp=datetime.now() - timedelta(minutes=10),
            dept="icu",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=5,
        )

        chain = trigger.get_escalation_chain(event)
        assert len(chain) == 2
        assert chain[0]["level"] == "L1"

    def test_get_timeout_minutes(self):
        """Test getting timeout minutes from config."""
        config = {
            "department_overrides": {
                "icu": {
                    "timeout_minutes": 5,
                }
            },
        }
        trigger = TimeoutTrigger(config)

        event = TimeoutEvent(
            order_id="order001",
            timestamp=datetime.now() - timedelta(minutes=10),
            dept="icu",
            drug_category="antibiotics",
            risk_level="high_risk",
            timeout_minutes=5,
        )

        timeout = trigger.get_timeout_minutes(event)
        assert timeout == 5


if __name__ == "__main__":
    pytest.main([__file__, "-v"])