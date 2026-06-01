"""Query commands for timeout orders and status."""
import sys
from pathlib import Path

# Add project root to path - parent.parent.parent goes to project root
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

import typer
from typing import Optional

from engine.queue import TimeoutPriorityQueue
from engine.scheduler import Scheduler
from config.loader import load_config
from audit.query import AuditQuery

query_app = typer.Typer(name="query", help="查询超时订单状态")


@query_app.command("timeout-orders")
def query_timeout_orders(
    dept: Optional[str] = typer.Option(None, "--dept", help="按科室过滤"),
    status: Optional[str] = typer.Option(None, "--status", help="按状态过滤 (pending/escalated/all)"),
    since: Optional[str] = typer.Option(None, "--since", help="起始时间 (ISO格式)"),
    until: Optional[str] = typer.Option(None, "--until", help="结束时间 (ISO格式)"),
    limit: int = typer.Option(100, "--limit", help="返回结果数量限制"),
):
    """查询当前积压的超时订单."""
    typer.echo("查询超时订单...")

    # Load config to get queue settings
    try:
        config = load_config()
    except FileNotFoundError:
        typer.echo("警告: 未找到配置文件，使用默认设置", err=True)
        config = {}

    # Initialize queue
    queue = TimeoutPriorityQueue()

    # Try to get events from scheduler if available
    try:
        scheduler = Scheduler()
        pending = scheduler.get_pending_events() if hasattr(scheduler, 'get_pending_events') else []

        # Filter by dept if specified
        if dept:
            pending = [e for e in pending if e.dept == dept]

        # Filter by status if specified
        if status == "escalated":
            pending = [e for e in pending if e.escalated]
        elif status == "pending":
            pending = [e for e in pending if not e.escalated]

        # Filter by time range if specified
        if since:
            since_dt = __import__("datetime").datetime.fromisoformat(since)
            pending = [e for e in pending if e.timestamp >= since_dt]
        if until:
            until_dt = __import__("datetime").datetime.fromisoformat(until)
            pending = [e for e in pending if e.timestamp <= until_dt]

        pending = pending[:limit]

    except Exception as e:
        typer.echo(f"警告: 无法从调度器获取事件: {e}", err=True)
        pending = []

    if not pending:
        typer.echo("没有待处理超时订单")
        return

    typer.echo(f"\n{'ORDER_ID':<30} {'科室':<20} {'风险等级':<12} {'超时(分钟)':<10} {'状态':<10}")
    typer.echo("-" * 85)

    for event in pending:
        status_str = "已升级" if event.escalated else "待处理"
        typer.echo(
            f"{event.order_id:<30} {event.dept:<20} {event.risk_level:<12} "
            f"{event.timeout_minutes:<10} {status_str:<10}"
        )

    typer.echo(f"\n共 {len(pending)} 条待处理记录")


@query_app.command("escalation-records")
def query_escalation_records(
    order_id: Optional[str] = typer.Option(None, "--order-id", help="按订单ID过滤"),
    dept: Optional[str] = typer.Option(None, "--dept", help="按科室过滤"),
    level: Optional[str] = typer.Option(None, "--level", help="按升级级别过滤 (L1/L2/L3)"),
    since: Optional[str] = typer.Option(None, "--since", help="起始时间 (ISO格式)"),
    until: Optional[str] = typer.Option(None, "--until", help="结束时间 (ISO格式)"),
    limit: int = typer.Option(100, "--limit", help="返回结果数量限制"),
):
    """查询升级记录."""
    typer.echo("查询升级记录...")

    try:
        query = AuditQuery()

        filters = {}
        if order_id:
            filters["order_id"] = order_id
        if dept:
            filters["dept"] = dept
        if level:
            filters["level"] = level
        if since:
            filters["since"] = since
        if until:
            filters["until"] = until

        records = query.query(filters=filters, limit=limit) if hasattr(query, 'query') else []

    except Exception as e:
        typer.echo(f"警告: 查询失败: {e}", err=True)
        records = []

    if not records:
        typer.echo("没有找到升级记录")
        return

    typer.echo(f"\n{'TIMESTAMP':<25} {'ORDER_ID':<30} {'ACTOR':<20} {'ACTION':<30}")
    typer.echo("-" * 110)

    for record in records:
        ts = record.get("timestamp", "N/A")[:25] if record.get("timestamp") else "N/A"
        oid = record.get("order_id", "N/A")[:30]
        actor = record.get("actor", "N/A")[:20]
        action = record.get("action", "N/A")[:30]
        typer.echo(f"{ts:<25} {oid:<30} {actor:<20} {action:<30}")

    typer.echo(f"\n共 {len(records)} 条记录")


@query_app.command("queue-stats")
def query_queue_stats():
    """显示队列统计信息."""
    typer.echo("队列统计信息...")

    try:
        scheduler = Scheduler()
        pending = scheduler.get_pending_events() if hasattr(scheduler, 'get_pending_events') else []

        total = len(pending)
        escalated = sum(1 for e in pending if e.escalated)
        pending_count = total - escalated

        # Group by department
        by_dept = {}
        for e in pending:
            by_dept[e.dept] = by_dept.get(e.dept, 0) + 1

        # Group by risk level
        by_risk = {}
        for e in pending:
            by_risk[e.risk_level] = by_risk.get(e.risk_level, 0) + 1

        typer.echo("\n=== 队列概览 ===")
        typer.echo(f"总待处理: {total}")
        typer.echo(f"待处理: {pending_count}")
        typer.echo(f"已升级: {escalated}")

        typer.echo("\n=== 按科室分布 ===")
        for dept, count in sorted(by_dept.items()):
            typer.echo(f"  {dept}: {count}")

        typer.echo("\n=== 按风险等级分布 ===")
        for risk, count in sorted(by_risk.items()):
            typer.echo(f"  {risk}: {count}")

    except Exception as e:
        typer.echo(f"警告: 获取统计信息失败: {e}", err=True)


if __name__ == "__main__":
    query_app()