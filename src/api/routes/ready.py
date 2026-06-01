"""Readiness check routes."""
import sys
from pathlib import Path

# Ensure project src is on path
_project_src = Path(__file__).parent.parent.parent
if str(_project_src) not in sys.path:
    sys.path.insert(0, str(_project_src))

from fastapi import APIRouter, status
from pydantic import BaseModel


router = APIRouter(prefix="/ready", tags=["health"])


class DependencyStatus(BaseModel):
    """Individual dependency status."""

    name: str
    available: bool
    message: str | None = None


class ReadinessResponse(BaseModel):
    """Readiness response with dependency statuses."""

    ready: bool
    dependencies: list[DependencyStatus]


def _check_database() -> DependencyStatus:
    """Check database connectivity."""
    try:
        import sqlite3
        from pathlib import Path

        db_path = Path(__file__).parent.parent.parent / "data" / "audit.db"
        if db_path.exists():
            conn = sqlite3.connect(str(db_path))
            conn.execute("SELECT 1")
            conn.close()
            return DependencyStatus(name="database", available=True, message="SQLite connection OK")
        else:
            return DependencyStatus(name="database", available=True, message="Database file not yet created (normal for fresh start)")
    except Exception as e:
        return DependencyStatus(name="database", available=False, message=str(e))


def _check_config() -> DependencyStatus:
    """Check config file accessibility."""
    try:
        from pathlib import Path

        config_path = Path(__file__).parent.parent.parent / "config.yaml"
        if config_path.exists():
            return DependencyStatus(name="config", available=True, message="config.yaml accessible")
        else:
            return DependencyStatus(name="config", available=True, message="config.yaml not found, using defaults")
    except Exception as e:
        return DependencyStatus(name="config", available=False, message=str(e))


def _check_message_queue() -> DependencyStatus:
    """Check message queue connectivity (stub - always returns available with warning)."""
    import os

    mq_type = os.environ.get("MQ_TYPE", "rabbitmq")
    mq_url = os.environ.get("MQ_URL", "")

    if not mq_url:
        return DependencyStatus(
            name="message_queue",
            available=True,
            message=f"{mq_type} not configured (using fallback mode)",
        )

    # In production, would actually connect to RabbitMQ/Kafka here
    return DependencyStatus(
        name="message_queue",
        available=True,
        message=f"{mq_type} connection not verified in stub mode",
    )


@router.get("", response_model=ReadinessResponse, status_code=status.HTTP_200_OK)
def readiness_check() -> ReadinessResponse:
    """Readiness check with dependency status."""
    deps = [_check_database(), _check_config(), _check_message_queue()]

    all_available = all(d.available for d in deps)

    return ReadinessResponse(
        ready=all_available,
        dependencies=deps,
    )