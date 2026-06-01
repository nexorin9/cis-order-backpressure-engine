"""Timeout status real-time query API."""
from datetime import datetime
from typing import Annotated, Optional

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, Field

router = APIRouter(prefix="/timeout-orders", tags=["timeout-status"])


class TimeoutOrderItem(BaseModel):
    """Single timeout order in the queue."""

    order_id: str
    timestamp: str
    dept: str
    drug_category: str
    risk_level: str
    timeout_minutes: int
    action: str
    escalated: bool
    priority_score: float
    queue_position: int | None = None


class TimeoutStatusResponse(BaseModel):
    """Timeout status response with pagination."""

    total: int
    page: int
    page_size: int
    items: list[TimeoutOrderItem]
    queue_total: int


class TimeoutStatsResponse(BaseModel):
    """Statistics for timeout orders."""

    total_pending: int
    by_dept: dict[str, int]
    by_risk_level: dict[str, int]
    escalated_count: int
    oldest_waiting_minutes: int | None


@router.get("", response_model=TimeoutStatusResponse)
def get_timeout_orders(
    page: Annotated[int, Query(ge=1, description="页码，从1开始")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="每页条目数")] = 20,
    dept: Annotated[Optional[str], Query(description="按科室过滤")] = None,
    risk_level: Annotated[Optional[str], Query(description="按风险等级过滤")] = None,
    action: Annotated[Optional[str], Query(description="按处置动作过滤（pass/suspend/block）")] = None,
    escalated: Annotated[Optional[bool], Query(description="是否已升级")] = None,
) -> TimeoutStatusResponse:
    """Get current timeout orders with pagination and filtering.

    Returns paginated list of timeout orders in the queue.
    """
    # Import here to avoid circular imports and use mock data for now
    # In production, this would query the actual queue
    # Import using direct module path
    import engine.queue
    TimeoutPriorityQueue = engine.queue.TimeoutPriorityQueue

    queue = TimeoutPriorityQueue()

    # Get all pending events
    all_items = queue.get_pending()

    # Apply filters
    filtered_items = all_items
    if dept:
        filtered_items = [i for i in filtered_items if i.dept == dept]
    if risk_level:
        filtered_items = [i for i in filtered_items if i.risk_level == risk_level]
    if action:
        filtered_items = [i for i in filtered_items if i.action.value == action]
    if escalated is not None:
        filtered_items = [i for i in filtered_items if i.escalated == escalated]

    # Sort by priority (highest first)
    sorted_items = sorted(filtered_items, key=lambda x: -x.priority_score)

    # Paginate
    total = len(sorted_items)
    start_idx = (page - 1) * page_size
    end_idx = start_idx + page_size
    page_items = sorted_items[start_idx:end_idx]

    items = []
    for e in page_items:
        pos = sorted_items.index(e) + 1
        items.append(TimeoutOrderItem(
            order_id=e.order_id,
            timestamp=e.timestamp.isoformat(),
            dept=e.dept,
            drug_category=e.drug_category,
            risk_level=e.risk_level,
            timeout_minutes=e.timeout_minutes,
            action=e.action.value,
            escalated=e.escalated,
            priority_score=e.priority_score,
            queue_position=pos,
        ))

    return TimeoutStatusResponse(
        total=total,
        page=page,
        page_size=page_size,
        items=items,
        queue_total=queue.size(),
    )


@router.get("/stats", response_model=TimeoutStatsResponse)
def get_timeout_stats(
    dept: Annotated[Optional[str], Query(description="Filter by department")] = None,
) -> TimeoutStatsResponse:
    """Get timeout order statistics.

    Returns aggregated statistics for monitoring and dashboards.
    """
    # Import using direct module path
    import engine.queue
    TimeoutPriorityQueue = engine.queue.TimeoutPriorityQueue

    queue = TimeoutPriorityQueue()
    all_items = queue.get_pending()

    if dept:
        all_items = [i for i in all_items if i.dept == dept]

    by_dept: dict[str, int] = {}
    by_risk: dict[str, int] = {}
    escalated_count = 0
    oldest_ts: Optional[datetime] = None

    for item in all_items:
        by_dept[item.dept] = by_dept.get(item.dept, 0) + 1
        by_risk[item.risk_level] = by_risk.get(item.risk_level, 0) + 1
        if item.escalated:
            escalated_count += 1
        if oldest_ts is None or item.timestamp < oldest_ts:
            oldest_ts = item.timestamp

    oldest_waiting = None
    if oldest_ts:
        oldest_waiting = int((datetime.now() - oldest_ts).total_seconds() / 60)

    return TimeoutStatsResponse(
        total_pending=len(all_items),
        by_dept=by_dept,
        by_risk_level=by_risk,
        escalated_count=escalated_count,
        oldest_waiting_minutes=oldest_waiting,
    )