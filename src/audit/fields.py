"""Audit log field models."""
from enum import Enum
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class EventType(str, Enum):
    """Audit event types."""
    ORDER_CREATED = "order_created"
    ORDER_SUBMITTED = "order_submitted"
    ORDER_CONFIRMED = "order_confirmed"
    ORDER_REJECTED = "order_rejected"
    TIMEOUT = "timeout"
    GRACE_CONFIRMED = "grace_confirmed"
    ESCALATION_TRIGGERED = "escalation_triggered"
    ESCALATION_RESPONSE = "escalation_response"
    ESCALATION_COMPLETE = "escalation_complete"
    STRATEGY_EXECUTED = "strategy_executed"
    STRATEGY_ALLOW = "strategy_allow"
    STRATEGY_SUSPEND = "strategy_suspend"
    STRATEGY_BLOCK = "strategy_block"
    CONFIG_VERSION_SAVED = "config_version_saved"
    CONFIG_VERSION_SWITCHED = "config_version_switched"
    CONFIG_VERSION_ROLLBACK = "config_version_rollback"
    API_KEY_CREATED = "api_key_created"
    API_KEY_REVOKED = "api_key_revoked"


class AuditFieldModel(BaseModel):
    """Audit log field model."""
    event_type: EventType
    actor: str = Field(description="User or system identifier")
    timestamp: str = Field(description="ISO format timestamp")
    action: str = Field(description="Action description")
    result: str = Field(description="Action result")
    signature_hash: Optional[str] = Field(default=None, description="HMAC signature hash")
    order_id: Optional[str] = Field(default=None, description="Order ID if applicable")
    reviewer_id: Optional[str] = Field(default=None, description="Reviewer ID if applicable")
    dept: Optional[str] = Field(default=None, description="Department if applicable")
    details: Optional[dict] = Field(default=None, description="Additional details")

    class Config:
        use_enum_values = True