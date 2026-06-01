"""Configuration validator: JSON Schema validation + conflict detection."""

import json
from typing import Any

from jsonschema import Draft7Validator, ValidationError, validators

from .schema import POLICY_SCHEMA


class ConfigValidationError(Exception):
    """Raised when configuration is invalid or has conflicts."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("\n".join(errors))


def validate_config(config: dict[str, Any]) -> list[str]:
    """Validate configuration against schema. Returns list of error messages."""
    errors = []

    # Schema validation
    validator = Draft7Validator(POLICY_SCHEMA)
    for err in validator.iter_errors(config):
        path = ".".join(str(p) for p in err.path) if err.path else "root"
        errors.append(f"[schema] {path}: {err.message}")

    # Conflict detection
    conflicts = _detect_conflicts(config)
    errors.extend(conflicts)

    return errors


def _detect_conflicts(config: dict[str, Any]) -> list[str]:
    """Detect conflicting configurations in departments section."""
    conflicts = []

    departments = config.get("departments", {})
    if not departments:
        return conflicts

    # Track (dept, drug, risk_level) -> first_timeout
    seen: dict[tuple[str, str, str], tuple[int, str]] = {}

    for dept, drugs in departments.items():
        if not isinstance(drugs, dict):
            continue
        for drug, risk_levels in drugs.items():
            if not isinstance(risk_levels, dict):
                continue
            for risk, settings in risk_levels.items():
                if not isinstance(settings, dict):
                    continue
                key = (dept, drug, risk)
                timeout = settings.get("timeout_minutes")
                if timeout is None:
                    continue
                if key in seen:
                    prev_timeout, prev_path = seen[key]
                    if prev_timeout != timeout:
                        conflicts.append(
                            f"[conflict] {dept}/{drug}/{risk}: "
                            f"conflicting timeout {timeout} vs previously seen {prev_timeout} at {prev_path}"
                        )
                else:
                    seen[key] = (timeout, f"{dept}/{drug}/{risk}")

    return conflicts


def is_valid(config: dict[str, Any]) -> bool:
    """Return True if config is valid, False otherwise."""
    return len(validate_config(config)) == 0
