"""Pydantic models for HIS order events."""

from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field, field_validator


class ConfirmStatus(str, Enum):
    """Order confirmation status enumeration."""
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    EXEMPTED = "exempted"  # 豁免（上级医师口头授权后补签）
    TIMEOUT = "timeout"  # 超时未复核


class ReviewerStatus(str, Enum):
    """Reviewer status enumeration."""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    TIMEOUT = "timeout"
    EXEMPTED = "exempted"


class PatientRiskLevel(str, Enum):
    """Patient risk level enumeration."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class OrderEvent(BaseModel):
    """HIS order event data model.

    Fields:
        order_id: Unique order identifier
        timestamp: Event occurrence timestamp (ISO format)
        rule_result: Rule matching result (pass/fail/hit)
        reviewer_id: Reviewer user ID
        confirm_status: Confirmation status
        dept: Department code
        patient_risk_level: Patient risk level
        drug_code: Drug/medication code (optional)
        drug_name: Drug/medication name (optional)
        order_type: Order type (optional)
        timeout_minutes: Configured timeout threshold (optional, from config)
    """
    order_id: str = Field(..., description="Unique order identifier")
    timestamp: datetime = Field(..., description="Event occurrence timestamp")
    rule_result: str = Field(..., description="Rule matching result")
    reviewer_id: str = Field(..., description="Reviewer user ID")
    confirm_status: ConfirmStatus = Field(..., description="Confirmation status")
    dept: str = Field(..., description="Department code")
    patient_risk_level: PatientRiskLevel = Field(..., description="Patient risk level")
    drug_code: Optional[str] = Field(None, description="Drug/medication code")
    drug_name: Optional[str] = Field(None, description="Drug/medication name")
    order_type: Optional[str] = Field(None, description="Order type")

    @field_validator("rule_result")
    @classmethod
    def validate_rule_result(cls, v: str) -> str:
        allowed = {"pass", "fail", "hit", "pending"}
        if v.lower() not in allowed:
            raise ValueError(f"rule_result must be one of {allowed}, got: {v}")
        return v.lower()

    @field_validator("dept")
    @classmethod
    def validate_dept(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("dept cannot be empty")
        return v.strip().upper()

    model_config = {
        "json_schema_extra": {
            "example": {
                "order_id": "ORD2025060100001",
                "timestamp": "2026-06-01T10:30:00",
                "rule_result": "hit",
                "reviewer_id": "PHARM_USER_001",
                "confirm_status": "pending",
                "dept": "CARDIO",
                "patient_risk_level": "high",
                "drug_code": "DRUG_A001",
                "drug_name": "某药品",
                "order_type": "normal"
            }
        }
    }