"""Metrics endpoint for Prometheus."""
import sys
from pathlib import Path

# Ensure project src is on path
_project_src = Path(__file__).parent.parent.parent
if str(_project_src) not in sys.path:
    sys.path.insert(0, str(_project_src))

from fastapi import APIRouter, Response
from pydantic import BaseModel


router = APIRouter(prefix="/metrics", tags=["metrics"])


class MetricsData(BaseModel):
    """Metrics data model."""

    timeout_queue_size: int = 0
    escalation_triggered_total: int = 0
    timeout_events_total: int = 0
    grace_confirmed_total: int = 0
    config_versions_total: int = 0
    uptime_seconds: float = 0.0


def _collect_queue_metrics() -> int:
    """Get current timeout queue size."""
    try:
        # Import engine components
        from engine.queue import TimeoutPriorityQueue

        queue = TimeoutPriorityQueue()
        return queue.size()
    except Exception:
        return 0


def _collect_escalation_metrics() -> int:
    """Get total escalation count from audit logs."""
    try:
        import sqlite3
        from pathlib import Path

        db_path = Path(__file__).parent.parent.parent / "data" / "audit.db"
        if db_path.exists():
            conn = sqlite3.connect(str(db_path))
            cursor = conn.execute(
                "SELECT COUNT(*) FROM audit_events WHERE event_type = 'ESCALATION_TRIGGERED'"
            )
            count = cursor.fetchone()[0]
            conn.close()
            return count
        return 0
    except Exception:
        return 0


def _collect_timeout_metrics() -> int:
    """Get total timeout count from audit logs."""
    try:
        import sqlite3
        from pathlib import Path

        db_path = Path(__file__).parent.parent.parent / "data" / "audit.db"
        if db_path.exists():
            conn = sqlite3.connect(str(db_path))
            cursor = conn.execute(
                "SELECT COUNT(*) FROM audit_events WHERE event_type = 'TIMEOUT'"
            )
            count = cursor.fetchone()[0]
            conn.close()
            return count
        return 0
    except Exception:
        return 0


def _collect_grace_metrics() -> int:
    """Get total grace confirmed count from audit logs."""
    try:
        import sqlite3
        from pathlib import Path

        db_path = Path(__file__).parent.parent.parent / "data" / "audit.db"
        if db_path.exists():
            conn = sqlite3.connect(str(db_path))
            cursor = conn.execute(
                "SELECT COUNT(*) FROM audit_events WHERE event_type = 'GRACE_CONFIRMED'"
            )
            count = cursor.fetchone()[0]
            conn.close()
            return count
        return 0
    except Exception:
        return 0


def _collect_config_version_metrics() -> int:
    """Get total config version count."""
    try:
        from pathlib import Path

        db_path = Path(__file__).parent.parent.parent / "data" / "audit.db"
        if db_path.exists():
            import sqlite3

            conn = sqlite3.connect(str(db_path))
            cursor = conn.execute("SELECT COUNT(*) FROM config_versions")
            count = cursor.fetchone()[0]
            conn.close()
            return count
        return 0
    except Exception:
        return 0


def _get_uptime() -> float:
    """Get approximate uptime since server start (placeholder)."""
    import time

    try:
        from fastapi import Request

        # This is a simplified uptime - in production would use process start time
        return 0.0
    except Exception:
        return 0.0


@router.get("", response_model=MetricsData)
def get_metrics() -> MetricsData:
    """Get Prometheus-format metrics."""
    return MetricsData(
        timeout_queue_size=_collect_queue_metrics(),
        escalation_triggered_total=_collect_escalation_metrics(),
        timeout_events_total=_collect_timeout_metrics(),
        grace_confirmed_total=_collect_grace_metrics(),
        config_versions_total=_collect_config_version_metrics(),
        uptime_seconds=_get_uptime(),
    )


@router.get("/prometheus")
def get_prometheus_metrics(response: Response) -> Response:
    """Get metrics in Prometheus text format."""
    metrics = get_metrics()

    lines = [
        "# HELP cis_timeout_queue_size Current size of timeout priority queue",
        "# TYPE cis_timeout_queue_size gauge",
        f"cis_timeout_queue_size {metrics.timeout_queue_size}",
        "",
        "# HELP cis_escalation_triggered_total Total number of escalations triggered",
        "# TYPE cis_escalation_triggered_total counter",
        f"cis_escalation_triggered_total {metrics.escalation_triggered_total}",
        "",
        "# HELP cis_timeout_events_total Total number of timeout events",
        "# TYPE cis_timeout_events_total counter",
        f"cis_timeout_events_total {metrics.timeout_events_total}",
        "",
        "# HELP cis_grace_confirmed_total Total number of grace period confirmations",
        "# TYPE cis_grace_confirmed_total counter",
        f"cis_grace_confirmed_total {metrics.grace_confirmed_total}",
        "",
        "# HELP cis_config_versions_total Total number of config versions saved",
        "# TYPE cis_config_versions_total gauge",
        f"cis_config_versions_total {metrics.config_versions_total}",
        "",
        "# HELP cis_uptime_seconds Server uptime in seconds",
        "# TYPE cis_uptime_seconds gauge",
        f"cis_uptime_seconds {metrics.uptime_seconds}",
        "",
    ]

    response.headers["Content-Type"] = "text/plain; charset=utf-8"
    return Response(content="\n".join(lines), media_type="text/plain")