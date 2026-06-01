"""Status report commands for monitoring and integration."""
import sys
from pathlib import Path
from typing import Optional

project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

import typer

from engine.queue import TimeoutPriorityQueue
from engine.scheduler import Scheduler, BaselineTask
from audit.query import AuditQuery

status_report_app = typer.Typer(name="status-report", help="上报当前超时积压与升级链状态")


def _get_queue_stats() -> dict:
    """Get current queue statistics."""
    stats = {
        "total": 0,
        "pending": 0,
        "escalated": 0,
        "by_dept": {},
        "by_risk": {},
    }
    try:
        scheduler = Scheduler()
        pending = scheduler.get_pending_events() if hasattr(scheduler, "get_pending_events") else []

        stats["total"] = len(pending)
        stats["escalated"] = sum(1 for e in pending if e.escalated)
        stats["pending"] = stats["total"] - stats["escalated"]

        for e in pending:
            stats["by_dept"][e.dept] = stats["by_dept"].get(e.dept, 0) + 1
            stats["by_risk"][e.risk_level] = stats["by_risk"].get(e.risk_level, 0) + 1

    except Exception as e:
        stats["error"] = str(e)

    return stats


def _get_escalation_stats() -> dict:
    """Get escalation statistics from audit logs."""
    stats = {
        "total": 0,
        "pending": 0,
        "completed": 0,
        "by_level": {},
        "avg_response_time": None,
    }
    try:
        query = AuditQuery()
        if hasattr(query, "query"):
            records = query.query(
                filters={"event_type": "ESCALATION_TRIGGERED"}, limit=10000
            )
            stats["total"] = len(records)

            # Count by level
            for record in records:
                level = record.get("level", "unknown")
                stats["by_level"][level] = stats["by_level"].get(level, 0) + 1

            # Get pending (no completion event)
            pending_query = AuditQuery()
            if hasattr(pending_query, "query"):
                pending = pending_query.query(
                    filters={"event_type": "ESCALATION_TRIGGERED"}, limit=10000
                )
                # Check which don't have COMPLETE events
                completed_ids = set()
                all_records = query.query(filters={}, limit=10000) if hasattr(query, "query") else []
                for r in all_records:
                    if r.get("event_type") == "COMPLETE" and r.get("order_id"):
                        completed_ids.add(r["order_id"])
                stats["pending"] = sum(
                    1 for r in pending if r.get("order_id") not in completed_ids
                )
                stats["completed"] = stats["total"] - stats["pending"]

    except Exception as e:
        stats["error"] = str(e)

    return stats


@status_report_app.command("queue")
def report_queue(
    format: str = typer.Option("text", "--format", "-f", help="输出格式 (text/json)"),
    dept: Optional[str] = typer.Option(None, "--dept", help="按科室过滤"),
):
    """上报当前超时队列积压状态."""
    stats = _get_queue_stats()

    if format == "json":
        import json
        if dept:
            filtered = {k: v for k, v in stats.items() if k != "by_dept"}
            filtered["dept_data"] = {dept: stats["by_dept"].get(dept, 0)}
            typer.echo(json.dumps(filtered, indent=2, ensure_ascii=False))
        else:
            typer.echo(json.dumps(stats, indent=2, ensure_ascii=False))
        return

    typer.echo("=== 超时队列状态 ===")
    if "error" in stats:
        typer.echo(f"错误: {stats['error']}", err=True)
        return

    typer.echo(f"总待处理: {stats['total']}")
    typer.echo(f"待处理: {stats['pending']}")
    typer.echo(f"已升级: {stats['escalated']}")

    if dept:
        typer.echo(f"\n科室 {dept}: {stats['by_dept'].get(dept, 0)} 条")
    else:
        typer.echo("\n按科室分布:")
        for d, count in sorted(stats["by_dept"].items()):
            typer.echo(f"  {d}: {count}")

    typer.echo("\n按风险等级分布:")
    for r, count in sorted(stats["by_risk"].items()):
        typer.echo(f"  {r}: {count}")


@status_report_app.command("escalation")
def report_escalation(
    format: str = typer.Option("text", "--format", "-f", help="输出格式 (text/json)"),
):
    """上报升级链触发统计."""
    stats = _get_escalation_stats()

    if format == "json":
        import json
        typer.echo(json.dumps(stats, indent=2, ensure_ascii=False))
        return

    typer.echo("=== 升级链状态 ===")
    if "error" in stats:
        typer.echo(f"错误: {stats['error']}", err=True)
        return

    typer.echo(f"总触发次数: {stats['total']}")
    typer.echo(f"待处理: {stats['pending']}")
    typer.echo(f"已完成: {stats['completed']}")

    typer.echo("\n按级别分布:")
    for level, count in sorted(stats.get("by_level", {}).items()):
        typer.echo(f"  {level}: {count}")


@status_report_app.command("full")
def report_full(
    format: str = typer.Option("text", "--format", "-f", help="输出格式 (text/json)"),
):
    """上报完整状态（队列 + 升级链）供监控台或消息总线使用."""
    queue_stats = _get_queue_stats()
    escalation_stats = _get_escalation_stats()

    full_status = {
        "timestamp": __import__("datetime").datetime.now().isoformat(),
        "service": "cis-order-backpressure-engine",
        "queue": queue_stats,
        "escalation": escalation_stats,
    }

    if format == "json":
        import json
        typer.echo(json.dumps(full_status, indent=2, ensure_ascii=False))
        return

    typer.echo("=== 完整状态上报 ===")
    typer.echo(f"时间: {full_status['timestamp']}")
    typer.echo(f"服务: {full_status['service']}")

    typer.echo("\n--- 超时队列 ---")
    typer.echo(f"总待处理: {queue_stats.get('total', 0)}")
    typer.echo(f"待处理: {queue_stats.get('pending', 0)}")
    typer.echo(f"已升级: {queue_stats.get('escalated', 0)}")

    typer.echo("\n--- 升级链 ---")
    typer.echo(f"总触发: {escalation_stats.get('total', 0)}")
    typer.echo(f"待处理: {escalation_stats.get('pending', 0)}")
    typer.echo(f"已完成: {escalation_stats.get('completed', 0)}")


if __name__ == "__main__":
    status_report_app()