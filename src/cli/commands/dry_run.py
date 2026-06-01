"""Dry-run mode: read config without executing actions."""
import sys
from pathlib import Path

project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

import typer

from config.loader import load_config
from config.validator import validate_config

dry_run_app = typer.Typer(name="dry-run", help="干跑模式：读取配置不执行，用于验证策略正确性")


@dry_run_app.command("config")
def dry_run_config(
    config_path: str = typer.Option("config.yaml", "--config", "-c", help="配置文件路径"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="详细输出"),
):
    """验证策略配置是否正确（不执行任何操作）."""
    typer.echo(f"干跑模式：验证配置文件 {config_path}")

    try:
        # Load config directly with yaml
        import yaml
        with open(config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
        typer.echo("✓ 配置文件加载成功")

        # Validate
        errors = validate_config(config)
        if errors:
            typer.echo("✗ 配置验证失败:", err=True)
            for err in errors:
                typer.echo(f"  - {err}", err=True)
            raise typer.Exit(1)

        typer.echo("✓ 配置验证通过")

        # Print summary if verbose
        if verbose:
            typer.echo("\n=== 配置摘要 ===")
            if "departments" in config:
                typer.echo(f"科室数量: {len(config['departments'])}")
                for dept, dept_config in config["departments"].items():
                    typer.echo(f"  {dept}:")
                    if "timeout_minutes" in dept_config:
                        typer.echo(f"    超时阈值: {dept_config['timeout_minutes']}分钟")
                    if "escalation_chain" in dept_config:
                        chain = dept_config["escalation_chain"]
                        typer.echo(f"    升级链: {' → '.join(chain) if isinstance(chain, list) else chain}")

            if "risk_levels" in config:
                typer.echo(f"\n风险等级: {', '.join(config['risk_levels'].keys())}")

    except FileNotFoundError:
        typer.echo(f"✗ 配置文件不存在: {config_path}", err=True)
        raise typer.Exit(1)
    except Exception as e:
        typer.echo(f"✗ 错误: {e}", err=True)
        raise typer.Exit(1)


@dry_run_app.command("queue")
def dry_run_queue():
    """检查队列状态（不触发任何超时事件）."""
    typer.echo("干跑模式：检查队列状态")

    try:
        from engine.queue import TimeoutPriorityQueue
        from engine.scheduler import Scheduler

        queue = TimeoutPriorityQueue()
        scheduler = Scheduler()

        # Get pending events
        pending = scheduler.get_pending_events() if hasattr(scheduler, "get_pending_events") else []

        typer.echo(f"队列当前大小: {queue.size()}")
        typer.echo(f"调度器待处理事件: {len(pending)}")

        if pending:
            typer.echo("\n待处理事件:")
            for e in pending[:10]:  # Show first 10
                typer.echo(f"  {e.order_id}: {e.dept}/{e.risk_level}, {e.timeout_minutes}min")
            if len(pending) > 10:
                typer.echo(f"  ... 还有 {len(pending) - 10} 条")

    except Exception as e:
        typer.echo(f"错误: {e}", err=True)


@dry_run_app.command("policy")
def dry_run_policy(
    order_id: str = typer.Option(..., "--order-id", "-o", help="医嘱订单ID"),
    dept: str = typer.Option("default", "--dept", "-d", help="科室"),
    risk_level: str = typer.Option("medium_risk", "--risk", "-r", help="风险等级"),
):
    """查询特定订单将触发的策略（不执行）."""
    typer.echo(f"干跑模式：查询订单 {order_id} 的策略")

    try:
        config = load_config()

        # Look up policy for this order
        dept_config = config.get("departments", {}).get(dept, {})
        timeout_minutes = dept_config.get("timeout_minutes", 30)
        escalation_chain = dept_config.get("escalation_chain", ["L1_pharmacist", "L2_dept_chief", "L3_medical_affairs"])

        typer.echo(f"\n=== 策略预测 ===")
        typer.echo(f"科室: {dept}")
        typer.echo(f"风险等级: {risk_level}")
        typer.echo(f"超时阈值: {timeout_minutes} 分钟")
        typer.echo(f"升级链: {' → '.join(escalation_chain) if isinstance(escalation_chain, list) else escalation_chain}")

        # Predict what would happen
        typer.echo(f"\n预测行为:")
        typer.echo(f"  1. 超时后 {timeout_minutes} 分钟未确认")
        typer.echo(f"  2. 触发升级通知 → {escalation_chain[0] if escalation_chain else 'N/A'}")
        if len(escalation_chain) > 1:
            typer.echo(f"  3. 若仍未处理 → {escalation_chain[1]}")
        if len(escalation_chain) > 2:
            typer.echo(f"  4. 若仍未处理 → {escalation_chain[2]}")

    except Exception as e:
        typer.echo(f"错误: {e}", err=True)


if __name__ == "__main__":
    dry_run_app()