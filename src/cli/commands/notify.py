"""Manual escalation notification commands."""
import sys
from pathlib import Path
from typing import Optional

project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

import typer

from engine.escalation_notifier import EscalationNotifier

notify_app = typer.Typer(name="notify", help="手动触发升级通知")


@notify_app.command("escalation")
def notify_escalation(
    order_id: str = typer.Option(..., "--order-id", "-o", help="医嘱订单ID"),
    level: str = typer.Option("L1", "--level", "-l", help="升级级别 (L1/L2/L3)"),
    role: str = typer.Option(..., "--role", "-r", help="目标角色"),
    method: str = typer.Option("message", "--method", "-m", help="通知方式 (message/sms)"),
    timeout_minutes: int = typer.Option(30, "--timeout", "-t", help="超时分钟数"),
    dept: Optional[str] = typer.Option(None, "--dept", "-d", help="科室"),
):
    """手动触发升级通知，发送给指定角色."""
    typer.echo(f"发送升级通知: 订单={order_id}, 级别={level}, 角色={role}")

    try:
        notifier = EscalationNotifier()
        result = notifier.notify_escalation(
            order_id=order_id,
            level=level,
            role=role,
            notify_method=method,
            timeout_minutes=timeout_minutes,
            dept=dept,
        )

        if result:
            typer.echo(f"✓ 升级通知已发送至 {role} ({method})")
        else:
            typer.echo(f"✗ 升级通知发送失败", err=True)

    except Exception as e:
        typer.echo(f"错误: {e}", err=True)
        raise typer.Exit(1)


@notify_app.command("confirmation")
def notify_confirmation(
    order_id: str = typer.Option(..., "--order-id", "-o", help="医嘱订单ID"),
    level: str = typer.Option("L1", "--level", "-l", help="升级级别 (L1/L2/L3)"),
    actor: str = typer.Option(..., "--actor", "-a", help="处理人"),
    result: str = typer.Option("completed", "--result", "-r", help="处理结果"),
):
    """发送升级处理确认通知."""
    typer.echo(f"发送确认通知: 订单={order_id}, 级别={level}, 处理人={actor}")

    try:
        notifier = EscalationNotifier()
        notify_result = notifier.notify_confirmation(
            order_id=order_id,
            level=level,
            actor=actor,
            result=result,
        )

        if notify_result:
            typer.echo(f"✓ 确认通知已发送")
        else:
            typer.echo(f"✗ 确认通知发送失败", err=True)

    except Exception as e:
        typer.echo(f"错误: {e}", err=True)
        raise typer.Exit(1)


if __name__ == "__main__":
    notify_app()