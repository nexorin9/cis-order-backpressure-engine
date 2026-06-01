"""CIS Order Backpressure Engine - Core Engine Module."""

from .queue import (
    TimeoutEvent,
    TimeoutAction,
    TimeoutPriorityQueue,
    create_timeout_event,
)
from .scheduler import Scheduler, BaselineTask
from .trigger import TimeoutTrigger
from .strategy import StrategyExecutor, EngineCore
from .escalation import EscalationExecutor
from .escalation_routes import (
    parse_escalation_chain,
    get_default_route,
    validate_escalation_chain,
    get_next_escalation_level,
)
from .escalation_notifier import EscalationNotifier, SMSGatewayStub

__all__ = [
    "TimeoutEvent",
    "TimeoutAction",
    "TimeoutPriorityQueue",
    "create_timeout_event",
    "Scheduler",
    "BaselineTask",
    "TimeoutTrigger",
    "StrategyExecutor",
    "EngineCore",
    "EscalationExecutor",
    "parse_escalation_chain",
    "get_default_route",
    "validate_escalation_chain",
    "get_next_escalation_level",
    "EscalationNotifier",
    "SMSGatewayStub",
]