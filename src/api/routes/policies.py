"""Policy CRUD routes."""
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, Field

from config.loader import load_config
from config.validator import ConfigValidationError, validate_config

router = APIRouter(prefix="/policies", tags=["policies"])


# Request/Response models
class PolicySettings(BaseModel):
    """Policy settings for a dept/drug/risk combination."""

    timeout_minutes: int = Field(..., ge=1, le=10080, description="超时阈值，单位：分钟")
    strategy: str = Field(..., pattern="^(pass|suspend|block)$", description="超时后的处置策略：放行/挂起/阻断")
    grace_minutes: int | None = Field(None, ge=0, le=1440, description="宽限期，允许延迟确认的分钟数")
    notify: list[str] | None = Field(
        default=None,
        description="通知方式，如 message_bus、sms 等",
    )


class DepartmentPolicies(BaseModel):
    """Policies for a department."""

    class DrugPolicies(BaseModel):
        """Policies for a drug within a department."""

        low: PolicySettings | None = None
        medium: PolicySettings | None = None
        high: PolicySettings | None = None
        critical: PolicySettings | None = None

    internal_medicine: DrugPolicies | None = None
    surgery: DrugPolicies | None = None
    icu: DrugPolicies | None = None
    emergency: DrugPolicies | None = None
    pediatrics: DrugPolicies | None = None
    oncology: DrugPolicies | None = None


class EscalationLevel(BaseModel):
    """Escalation level configuration."""

    role: str = Field(..., min_length=1)
    notify: list[str] = Field(..., description="Notification methods")


class PolicyConfig(BaseModel):
    """Full policy configuration."""

    departments: dict[str, dict[str, dict[str, PolicySettings]]] = Field(
        default_factory=dict,
        description="Department → drug → risk_level → settings",
    )
    escalation: dict[str, EscalationLevel] = Field(
        ...,
        description="Escalation chain (l1, l2, l3)",
    )


class PolicyResponse(BaseModel):
    """Policy response with metadata."""

    version: str | None = None
    patch: int | None = None
    config: dict
    is_valid: bool
    validation_errors: list[str] = []


class PolicyListItem(BaseModel):
    """Policy version list item."""

    version: str
    patch: int
    actor: str | None
    created_at: str
    comment: str | None


# In-memory current config (loaded from config.yaml)
_current_config: dict | None = None


def get_current_config() -> dict:
    """Get current config, loading from file if needed."""
    global _current_config
    if _current_config is None:
        try:
            _current_config = load_config()
        except FileNotFoundError:
            _current_config = {"departments": {}, "escalation": {"l1": {"role": "pharmacist", "notify": ["message_bus"]}, "l2": {"role": "dept_chief", "notify": ["message_bus"]}, "l3": {"role": "medical_affairs", "notify": ["sms"]}}}
    return _current_config


def reload_config() -> None:
    """Force reload of config from file."""
    global _current_config
    _current_config = None


@router.get("", response_model=PolicyResponse)
def get_policy(
    version: str | None = Query(None, description="Specific version to fetch"),
    patch: int | None = Query(None, description="Specific patch to fetch"),
) -> PolicyResponse:
    """Get current policy configuration or a specific version."""
    from config import version as version_mgr

    if version and patch:
        config = version_mgr.load_version(version, patch)
        if config is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Version {version}.{patch} not found",
            )
        errors = validate_config(config)
        return PolicyResponse(
            version=version,
            patch=patch,
            config=config,
            is_valid=len(errors) == 0,
            validation_errors=errors,
        )

    config = get_current_config()
    errors = validate_config(config)
    return PolicyResponse(
        version=None,
        patch=None,
        config=config,
        is_valid=len(errors) == 0,
        validation_errors=errors,
    )


@router.get("/versions", response_model=list[PolicyListItem])
def list_policy_versions() -> list[PolicyListItem]:
    """List all saved policy versions."""
    from config import version as version_mgr

    versions = version_mgr.list_versions()
    return [PolicyListItem(**v) for v in versions]


@router.post("", response_model=PolicyResponse, status_code=status.HTTP_201_CREATED)
def create_policy(
    policy: PolicyConfig,
    comment: str | None = Query(None, description="Version comment"),
    actor: str | None = Query(None, description="Actor making the change"),
) -> PolicyResponse:
    """Create a new policy configuration."""
    from config import version as version_mgr

    config = policy.model_dump()

    # Validate
    errors = validate_config(config)
    if errors:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"message": "Configuration validation failed", "errors": errors},
        )

    # Save version
    ver, patch = version_mgr.save_version(config, actor=actor, comment=comment)

    # Update current config in memory
    global _current_config
    _current_config = config

    return PolicyResponse(
        version=ver,
        patch=patch,
        config=config,
        is_valid=True,
        validation_errors=[],
    )


@router.put("", response_model=PolicyResponse)
def update_policy(
    policy: PolicyConfig,
    comment: str | None = Query(None, description="Version comment"),
    actor: str | None = Query(None, description="Actor making the change"),
) -> PolicyResponse:
    """Update policy configuration (creates new version)."""
    return create_policy(policy, comment=comment, actor=actor)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_policy(
    version: str = Query(..., description="Version to delete"),
    patch: int = Query(..., description="Patch to delete"),
) -> None:
    """Delete a specific policy version (cannot delete current)."""
    from config import version as version_mgr

    current_ver, current_patch = version_mgr.list_versions()[0] if version_mgr.list_versions() else (None, None)

    if current_ver == version and current_patch == patch:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete the current active version",
        )

    # Load and check it's not the only version
    if len(version_mgr.list_versions()) <= 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete the last remaining version",
        )

    # Note: version_mgr doesn't have delete_version, would need to implement
    # For now, raise not implemented
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Delete not yet implemented",
    )