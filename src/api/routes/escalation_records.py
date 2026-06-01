"""Escalation records query API."""
from datetime import datetime
from typing import Annotated, Optional

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, Field

router = APIRouter(prefix="/escalation-records", tags=["escalation-records"])


class EscalationRecordItem(BaseModel):
    """Single escalation record."""

    order_id: str
    level: str
    role: str
    notify_method: str
    triggered_at: str
    response_at: Optional[str] = None
    action_taken: Optional[str] = None
    result: str
    actor: Optional[str] = None
    waiting_minutes: Optional[int] = None


class EscalationListResponse(BaseModel):
    """Escalation records list with pagination."""

    total: int
    page: int
    page_size: int
    items: list[EscalationRecordItem]


class EscalationStatsResponse(BaseModel):
    """Escalation statistics."""

    total_escalations: int
    pending_count: int
    completed_count: int
    by_level: dict[str, int]
    by_dept: dict[str, int]
    avg_response_minutes: float | None


@router.get("", response_model=EscalationListResponse)
def get_escalation_records(
    page: Annotated[int, Query(ge=1, description="Page number")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Items per page")] = 20,
    order_id: Annotated[Optional[str], Query(description="Filter by order ID")] = None,
    level: Annotated[Optional[str], Query(description="Filter by escalation level (L1/L2/L3)")] = None,
    status_filter: Annotated[Optional[str], Query(description="Filter by status (pending/completed)")] = None,
    start_date: Annotated[Optional[str], Query(description="Start date (ISO format)")] = None,
    end_date: Annotated[Optional[str], Query(description="End date (ISO format)")] = None,
) -> EscalationListResponse:
    """Get escalation records with filtering and pagination.

    Query historical escalation triggers and their outcomes.
    """
    # Import using direct module path
    import engine.escalation as esc_module
    EscalationExecutor = esc_module.EscalationExecutor

    # Get escalation state (in-memory for now, would be persisted in production)
    executor = EscalationExecutor(escalation_config=[
        {"level": "L1", "role": "pharmacist", "notify": ["message"]},
        {"level": "L2", "role": "dept_chief", "notify": ["message"]},
        {"level": "L3", "role": "medical_affairs", "notify": ["sms"]},
    ])

    # Get all pending escalations
    pending = executor.get_pending_escalations()

    # Build records (in production would query from audit logs)
    items = []
    for record in pending:
        # Filter by order_id
        if order_id and record.get("order_id") != order_id:
            continue

        # Filter by level
        if level and record.get("level") != level:
            continue

        # Filter by status
        if status_filter == "completed" and record.get("result") == "pending":
            continue
        if status_filter == "pending" and record.get("result") != "pending":
            continue

        # Calculate waiting time
        waiting_minutes = None
        if record.get("triggered_at"):
            try:
                triggered = datetime.fromisoformat(record["triggered_at"].replace("Z", "+00:00"))
                waiting_minutes = int((datetime.now() - triggered.replace(tzinfo=None)).total_seconds() / 60)
            except (ValueError, TypeError):
                pass

        items.append(EscalationRecordItem(
            order_id=record.get("order_id", ""),
            level=record.get("level", ""),
            role=record.get("role", ""),
            notify_method=record.get("notify_method", ""),
            triggered_at=record.get("triggered_at", ""),
            response_at=record.get("response_at"),
            action_taken=record.get("action_taken"),
            result=record.get("result", "pending"),
            actor=record.get("actor"),
            waiting_minutes=waiting_minutes,
        ))

    # Sort by triggered_at descending
    items.sort(key=lambda x: x.triggered_at or "", reverse=True)

    # Paginate
    total = len(items)
    start_idx = (page - 1) * page_size
    end_idx = start_idx + page_size
    page_items = items[start_idx:end_idx]

    return EscalationListResponse(
        total=total,
        page=page,
        page_size=page_size,
        items=page_items,
    )


@router.get("/stats", response_model=EscalationStatsResponse)
def get_escalation_stats(
    dept: Annotated[Optional[str], Query(description="Filter by department")] = None,
) -> EscalationStatsResponse:
    """Get escalation statistics.

    Returns aggregated stats for monitoring dashboards.
    """
    # Import using direct module path
    import engine.escalation as esc_module
    EscalationExecutor = esc_module.EscalationExecutor

    executor = EscalationExecutor(escalation_config=[
        {"level": "L1", "role": "pharmacist", "notify": ["message"]},
        {"level": "L2", "role": "dept_chief", "notify": ["message"]},
        {"level": "L3", "role": "medical_affairs", "notify": ["sms"]},
    ])

    pending = executor.get_pending_escalations()
    all_items = pending  # In production would combine with historical data

    by_level: dict[str, int] = {}
    by_dept: dict[str, int] = {}
    completed_count = 0
    response_times: list[float] = []

    for record in all_items:
        level = record.get("level", "unknown")
        by_level[level] = by_level.get(level, 0) + 1

        if record.get("result") != "pending":
            completed_count += 1
            # Calculate response time if available
            if record.get("triggered_at") and record.get("response_at"):
                try:
                    triggered = datetime.fromisoformat(record["triggered_at"].replace("Z", "+00:00"))
                    response = datetime.fromisoformat(record["response_at"].replace("Z", "+00:00"))
                    response_minutes = (response - triggered).total_seconds() / 60
                    response_times.append(response_minutes)
                except (ValueError, TypeError):
                    pass
        else:
            if dept is None:  # Just count pending without dept filter
                pass

    avg_response = sum(response_times) / len(response_times) if response_times else None

    return EscalationStatsResponse(
        total_escalations=len(all_items),
        pending_count=len([r for r in all_items if r.get("result") == "pending"]),
        completed_count=completed_count,
        by_level=by_level,
        by_dept=by_dept,
        avg_response_minutes=avg_response,
    )


@router.get("/pending", response_model=EscalationListResponse)
def get_pending_escalations(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> EscalationListResponse:
    """Get all pending escalation records.

    Convenience endpoint for monitoring dashboards.
    """
    return get_escalation_records(
        page=page,
        page_size=page_size,
        status_filter="pending",
    )