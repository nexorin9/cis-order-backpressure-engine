"""Order detail and complete audit chain query API."""
from typing import Annotated, Optional

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, Field

router = APIRouter(prefix="/order-detail", tags=["order-detail"])


class AuditChainItem(BaseModel):
    """Single audit chain entry for an order."""

    event_type: str
    timestamp: str
    actor: str
    action: str
    result: str
    signature_hash: Optional[str] = None
    details: Optional[dict] = None


class OrderDetailResponse(BaseModel):
    """Complete order detail with audit chain."""

    order_id: str
    basic_info: dict
    timeout_events: list[dict]
    escalation_records: list[dict]
    audit_chain: list[AuditChainItem]
    complete: bool


class OrderListResponse(BaseModel):
    """List of orders with basic info."""

    total: int
    page: int
    page_size: int
    orders: list[dict]


@router.get("/{order_id}", response_model=OrderDetailResponse)
def get_order_detail(
    order_id: str,
) -> OrderDetailResponse:
    """Get complete detail for a single order including full audit chain.

    Returns all information about an order: basic info, timeout events,
    escalation history, and complete audit trail.
    """
    # Import using direct module path
    import audit.query as audit_query_module
    AuditQuery = audit_query_module.AuditQuery

    query = AuditQuery(base_dir="data/audit")

    # Query all audit logs for this order
    audit_records = query.query_by_order_id(order_id)

    # Build audit chain
    audit_chain = [
        AuditChainItem(
            event_type=r.get("event_type", ""),
            timestamp=r.get("timestamp", ""),
            actor=r.get("actor", ""),
            action=r.get("action", ""),
            result=r.get("result", ""),
            signature_hash=r.get("signature_hash"),
            details=r.get("details"),
        )
        for r in audit_records
    ]

    # Extract timeout events and escalations from audit chain
    timeout_events = [
        r for r in audit_records
        if r.get("event_type") in ("timeout", "timeout_triggered", "grace_confirmed")
    ]
    escalation_records = [
        r for r in audit_records
        if r.get("event_type") in ("escalation_triggered", "escalation_response")
    ]

    # Get basic info from first record
    basic_info = audit_records[0] if audit_records else {"order_id": order_id}
    basic_info = {
        "order_id": order_id,
        "dept": basic_info.get("dept", ""),
        "reviewer_id": basic_info.get("reviewer_id", ""),
        "first_event": basic_info.get("timestamp", ""),
    }

    return OrderDetailResponse(
        order_id=order_id,
        basic_info=basic_info,
        timeout_events=timeout_events,
        escalation_records=escalation_records,
        audit_chain=audit_chain,
        complete=len(audit_chain) > 0,
    )


@router.get("", response_model=OrderListResponse)
def list_orders(
    page: Annotated[int, Query(ge=1, description="Page number")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Items per page")] = 20,
    dept: Annotated[Optional[str], Query(description="Filter by department")] = None,
    has_timeout: Annotated[Optional[bool], Query(description="Filter orders with timeout")] = None,
    has_escalation: Annotated[Optional[bool], Query(description="Filter orders with escalation")] = None,
) -> OrderListResponse:
    """List orders with basic info, optionally filtered.

    Useful for order lookup and selection interfaces.
    """
    # Import using direct module path
    import audit.query as audit_query_module
    AuditQuery = audit_query_module.AuditQuery

    query = AuditQuery(base_dir="data/audit")

    # Get all order IDs from audit logs
    # In production would use a more efficient query
    all_order_ids: set[str] = set()

    event_types = query._get_all_event_types()
    for et in event_types:
        path = query.base_dir / f"{et}.jsonl"
        if not path.exists():
            continue
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                import json
                try:
                    record = json.loads(line)
                    if oid := record.get("order_id"):
                        all_order_ids.add(oid)
                except json.JSONDecodeError:
                    continue

    # Build order list
    orders = []
    for oid in all_order_ids:
        records = query.query_by_order_id(oid)

        # Apply filters
        if dept:
            if not any(r.get("dept") == dept for r in records):
                continue

        if has_timeout:
            has_timeout_ev = any(r.get("event_type") in ("timeout", "timeout_triggered") for r in records)
            if not has_timeout_ev:
                continue

        if has_escalation:
            has_esc = any(r.get("event_type") in ("escalation_triggered", "escalation_response") for r in records)
            if not has_esc:
                continue

        # Get basic info
        first_record = records[0] if records else {}
        orders.append({
            "order_id": oid,
            "dept": first_record.get("dept", ""),
            "first_event": first_record.get("timestamp", ""),
            "event_count": len(records),
        })

    # Sort by first_event descending
    orders.sort(key=lambda x: x.get("first_event", ""), reverse=True)

    # Paginate
    total = len(orders)
    start_idx = (page - 1) * page_size
    end_idx = start_idx + page_size
    page_orders = orders[start_idx:end_idx]

    return OrderListResponse(
        total=total,
        page=page,
        page_size=page_size,
        orders=page_orders,
    )