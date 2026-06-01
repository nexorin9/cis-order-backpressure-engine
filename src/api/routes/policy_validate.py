"""Policy validation API."""
from fastapi import APIRouter, status
from pydantic import BaseModel

from config.validator import validate_config

router = APIRouter(prefix="/policy-validate", tags=["policy-validation"])


class ValidateRequest(BaseModel):
    """Validation request."""

    config: dict


class ValidateResponse(BaseModel):
    """Validation response."""

    valid: bool
    errors: list[str]


@router.post("", response_model=ValidateResponse)
def validate_policy(config: ValidateRequest) -> ValidateResponse:
    """Validate a policy configuration YAML/config."""
    errors = validate_config(config.config)
    return ValidateResponse(
        valid=len(errors) == 0,
        errors=errors,
    )