"""Config export commands."""
import sys
from pathlib import Path

import typer

project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from config.loader import load_config
from config.version import list_versions, load_version

config_export_app = typer.Typer(name="config-export", help="导出策略配置")


@config_export_app.command("current")
def export_current(
    output: str = typer.Option("config_current.yaml", "--output", "-o", help="输出文件路径"),
):
    """导出当前激活的配置."""
    typer.echo(f"导出当前配置到 {output}...")

    try:
        import yaml
        config = load_config()

        with open(output, "w", encoding="utf-8") as f:
            yaml.dump(config, f, allow_unicode=True, default_flow_style=False)

        typer.echo(f"✓ 已导出当前配置到 {output}")

    except Exception as e:
        typer.echo(f"错误: 导出失败 - {e}", err=True)
        raise typer.Exit(1)


@config_export_app.command("version")
def export_version(
    version_id: str = typer.Argument(..., help="版本ID或版本号 (如 'v3' 或 '3')"),
    output: str = typer.Option("config_export.yaml", "--output", "-o", help="输出文件路径"),
):
    """导出指定版本的配置."""
    typer.echo(f"导出版本 {version_id} 到 {output}...")

    try:
        import yaml
        config = load_version(version_id)

        with open(output, "w", encoding="utf-8") as f:
            yaml.dump(config, f, allow_unicode=True, default_flow_style=False)

        typer.echo(f"✓ 已导出版本 {version_id} 到 {output}")

    except Exception as e:
        typer.echo(f"错误: 导出失败 - {e}", err=True)
        raise typer.Exit(1)


@config_export_app.command("list")
def export_list():
    """列出所有配置版本."""
    typer.echo("配置版本列表:")

    try:
        versions = list_versions()

        if not versions:
            typer.echo("没有保存的配置版本")
            return

        # Get current version (first in list is typically current)
        current = versions[0] if versions else {}

        typer.echo(f"\n{'版本':<8} {'补丁':<8} {'操作者':<15} {'时间':<25} {'备注':<30}")
        typer.echo("-" * 95)

        for v in versions:
            version_str = f"v{v['version']}"
            patch_str = f"p{v['patch']}"
            actor = v.get('actor', 'N/A')[:15]
            created = v.get('created_at', '')[:25]
            comment = v.get('comment', '')[:30]
            current_marker = " (当前)" if v.get('is_current') else ""
            typer.echo(f"{version_str:<8} {patch_str:<8} {actor:<15} {created:<25} {comment:<30}{current_marker}")

    except Exception as e:
        typer.echo(f"错误: 获取版本列表失败 - {e}", err=True)
        raise typer.Exit(1)


@config_export_app.command("diff")
def export_diff(
    version_a: str = typer.Argument(..., help="版本A (如 'v2')"),
    version_b: str = typer.Argument(..., help="版本B (如 'v3')"),
):
    """比较两个版本的配置差异."""
    typer.echo(f"比较版本 {version_a} 和 {version_b}...")

    try:
        config_a = load_version(version_a)
        config_b = load_version(version_b)

        # Simple diff: show keys that differ
        all_keys = set(config_a.keys()) | set(config_b.keys())

        typer.echo("\n=== 配置差异 ===")

        for key in sorted(all_keys):
            val_a = config_a.get(key)
            val_b = config_b.get(key)

            if val_a != val_b:
                typer.echo(f"\n【{key}】")
                typer.echo(f"  {version_a}: {val_a}")
                typer.echo(f"  {version_b}: {val_b}")

        typer.echo("\n=== 差异结束 ===")

    except Exception as e:
        typer.echo(f"错误: 比较失败 - {e}", err=True)
        raise typer.Exit(1)


if __name__ == "__main__":
    config_export_app()