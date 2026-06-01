"""Audit module - provides audit logging functionality."""
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from .fields import AuditFieldModel, EventType
from .writer import AuditWriter
from .rotation import AuditRotation
from .hmac_chain import HMACChip
from .verify import ChainVerifier
from .tamper_detector import TamperDetector

logger = logging.getLogger(__name__)

AUDIT_LOG_DIR = Path("data/audit")
AUDIT_LOG_FILE = AUDIT_LOG_DIR / "audit.jsonl"


def ensure_audit_dir() -> None:
    AUDIT_LOG_DIR.mkdir(parents=True, exist_ok=True)


def write_audit_log(
    event_type: str,
    actor: str,
    action: str,
    result: str,
    order_id: str | None = None,
    extra_fields: dict[str, Any] | None = None,
) -> None:
    ensure_audit_dir()
    entry = {
        "event_type": event_type,
        "actor": actor,
        "action": action,
        "result": result,
        "timestamp": datetime.now().isoformat(),
    }
    if order_id:
        entry["order_id"] = order_id
    if extra_fields:
        entry.update(extra_fields)
    try:
        with open(AUDIT_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception as e:
        logger.error(f"Failed to write audit log: {e}")


__all__ = [
    "AuditFieldModel",
    "EventType",
    "AuditWriter",
    "AuditRotation",
    "write_audit_log",
    "ensure_audit_dir",
    "HMACChip",
    "ChainVerifier",
    "TamperDetector",
]