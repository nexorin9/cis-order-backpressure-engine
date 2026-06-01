"""Escalation routes configuration parser."""

import logging
from typing import Any

logger = logging.getLogger(__name__)


# Role to notification channel mapping
ROLE_NOTIFY_MAP = {
    "pharmacist": "message",
    "clinical_pharmacist": "message",
    "dept_medical_chief": "message",
    "icu_attending": "sms",
    "oncologist_attending": "sms",
    "medical_affairs_duty": "sms",
    "blood_bank_technician": "message",
    "attending_physician": "message",
    "department_chief": "message",
}

# Default escalation chains by department type
DEFAULT_ESCALATION_ROUTES = {
    "internal_medicine": [
        {"level": "L1", "role": "pharmacist", "notify": "message"},
        {"level": "L2", "role": "dept_medical_chief", "notify": "message"},
        {"level": "L3", "role": "medical_affairs_duty", "notify": "sms"},
    ],
    "icu": [
        {"level": "L1", "role": "pharmacist", "notify": "sms"},
        {"level": "L2", "role": "icu_attending", "notify": "sms"},
        {"level": "L3", "role": "medical_affairs_duty", "notify": "sms"},
    ],
    "blood_bank": [
        {"level": "L1", "role": "blood_bank_technician", "notify": "message"},
        {"level": "L2", "role": "dept_medical_chief", "notify": "sms"},
    ],
    "surgery": [
        {"level": "L1", "role": "pharmacist", "notify": "message"},
        {"level": "L2", "role": "dept_medical_chief", "notify": "message"},
        {"level": "L3", "role": "medical_affairs_duty", "notify": "sms"},
    ],
    "emergency": [
        {"level": "L1", "role": "pharmacist", "notify": "sms"},
        {"level": "L2", "role": "dept_medical_chief", "notify": "sms"},
        {"level": "L3", "role": "medical_affairs_duty", "notify": "sms"},
    ],
    "outpatient": [
        {"level": "L1", "role": "pharmacist", "notify": "message"},
    ],
    "default": [
        {"level": "L1", "role": "pharmacist", "notify": "message"},
        {"level": "L2", "role": "dept_medical_chief", "notify": "message"},
        {"level": "L3", "role": "medical_affairs_duty", "notify": "sms"},
    ],
}


def parse_escalation_chain(
    config: dict[str, Any],
    dept: str | None = None,
    drug_category: str | None = None,
    risk_level: str | None = None,
) -> list[dict[str, Any]]:
    """Parse escalation chain from configuration.

    Priority: risk_level > drug_category > department > defaults

    Args:
        config: Full configuration dict
        dept: Department name
        drug_category: Drug category name
        risk_level: Risk level name

    Returns:
        List of escalation steps
    """
    chain = []

    # Check risk level overrides
    if risk_level:
        risk_overrides = config.get("risk_level_overrides", {})
        if risk_level in risk_overrides:
            chain = risk_overrides[risk_level].get("escalation_chain", [])
            logger.debug(f"Using risk_level escalation chain for {risk_level}")

    # Check drug category overrides
    if not chain and drug_category:
        drug_overrides = config.get("drug_category_overrides", {})
        if drug_category in drug_overrides:
            chain = drug_overrides[drug_category].get("escalation_chain", [])
            logger.debug(f"Using drug_category escalation chain for {drug_category}")

    # Check department overrides
    if not chain and dept:
        dept_overrides = config.get("department_overrides", {})
        if dept in dept_overrides:
            chain = dept_overrides[dept].get("escalation_chain", [])
            logger.debug(f"Using department escalation chain for {dept}")

    # Fall back to defaults
    if not chain:
        chain = config.get("defaults", {}).get("escalation_chain", [])
        logger.debug("Using default escalation chain")

    # Normalize the chain
    normalized = normalize_escalation_chain(chain)

    return normalized


def normalize_escalation_chain(
    chain: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Normalize escalation chain with defaults.

    Args:
        chain: Raw escalation chain from config

    Returns:
        Normalized chain with all required fields
    """
    normalized = []
    for step in chain:
        level = step.get("level", "L1")
        role = step.get("role", "pharmacist")
        notify = step.get("notify", ROLE_NOTIFY_MAP.get(role, "message"))

        normalized.append({
            "level": level,
            "role": role,
            "notify": notify,
        })

    return normalized


def get_default_route(dept: str | None = None) -> list[dict[str, Any]]:
    """Get default escalation route for a department.

    Args:
        dept: Department name

    Returns:
        Default escalation chain for the department
    """
    if dept and dept in DEFAULT_ESCALATION_ROUTES:
        return DEFAULT_ESCALATION_ROUTES[dept].copy()
    return DEFAULT_ESCALATION_ROUTES["default"].copy()


def validate_escalation_chain(
    chain: list[dict[str, Any]],
) -> tuple[bool, str]:
    """Validate an escalation chain.

    Args:
        chain: Escalation chain to validate

    Returns:
        (is_valid, error_message)
    """
    if not chain:
        return False, "Escalation chain is empty"

    levels_seen = set()
    for step in chain:
        level = step.get("level")
        if not level:
            return False, "Missing level in escalation step"

        if level in levels_seen:
            return False, f"Duplicate level {level} in escalation chain"

        levels_seen.add(level)

        role = step.get("role")
        if not role:
            return False, f"Missing role for level {level}"

    return True, ""


def get_next_escalation_level(
    chain: list[dict[str, Any]],
    current_level: str,
) -> str | None:
    """Get the next escalation level after current.

    Args:
        chain: Escalation chain
        current_level: Current level (L1, L2, L3)

    Returns:
        Next level or None if no more levels
    """
    level_order = ["L1", "L2", "L3"]
    try:
        current_idx = level_order.index(current_level)
        if current_idx < len(level_order) - 1:
            return level_order[current_idx + 1]
    except ValueError:
        pass

    return None