"""Config import commands."""
import sys
from pathlib import Path

import typer
from typing import Optional

project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from config.loader import load_config
from config.validator import validate_config
from config.version import save_version

config_import_app = typer.Typer(name="config-import", help="导入策略配置")


@config_import_app.command("validate")
def config_validate(
    file: str = typer.Argument(..., help="配置文件路径 (YAML)"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="显示详细验证信息"),
):
    """验证策略配置文件."""
    typer.echo(f"验证配置文件: {file}")

    try:
        config = load_config(file)
    except FileNotFoundError:
        typer.echo(f"错误: 找不到配置文件: {file}", err=True)
        raise typer.Exit(1)
    except Exception as e:
        typer.echo(f"错误: 读取配置文件失败 - {e}", err=True)
        raise typer.Exit(1)

    errors = validate_config(config)

    if not errors:
        typer.echo("✓ 配置文件验证通过")
        if verbose:
            typer.echo("\n配置概要:")
            typer.echo(f"  默认超时: {config.get('defaults', {}).get('timeout_minutes', 'N/A')} 分钟")
            depts = config.get('department_overrides', {})
            typer.echo(f"  科室覆盖数: {len(depts)}")
            drugs = config.get('drug_category_overrides', {})
            typer.echo(f"  药品类别覆盖数: {len(drugs)}")
    else:
        typer.echo("✗ 配置文件验证失败:")
        for error in errors:
            typer.echo(f"  - {error}")
        raise typer.Exit(1)


@config_import_app.command("save")
def config_save(
    file: str = typer.Argument(..., help="配置文件路径 (YAML)"),
    comment: Optional[str] = typer.Option(None, "--comment", "-m", help="版本备注"),
    actor: str = typer.Option("cli", "--actor", help="操作者"),
):
    """验证并保存策略配置（创建新版本）."""
    typer.echo(f"导入并保存配置文件: {file}")

    # Validate first
    try:
        config = load_config(file)
    except FileNotFoundError:
        typer.echo(f"错误: 找不到配置文件: {file}", err=True)
        raise typer.Exit(1)
    except Exception as e:
        typer.echo(f"错误: 读取配置文件失败 - {e}", err=True)
        raise typer.Exit(1)

    errors = validate_config(config)

    if errors:
        typer.echo("✗ 配置文件验证失败:")
        for error in errors:
            typer.echo(f"  - {error}")
        raise typer.Exit(1)

    # Save version
    try:
        version_info = save_version(
            config_yaml=config,
            actor=actor,
            comment=comment or f"Imported from {file}"
        )
        typer.echo("✓ 配置已保存")
        typer.echo(f"  版本号: {version_info['version']}.{version_info['patch']}")
        typer.echo(f"  版本ID: {version_info['id']}")
    except Exception as e:
        typer.echo(f"错误: 保存配置失败 - {e}", err=True)
        raise typer.Exit(1)


@config_import_app.command("test")
def config_test(
    file: str = typer.Argument(..., help="配置文件路径 (YAML)"),
):
    """测试配置（干跑模式，不保存）."""
    typer.echo(f"测试配置文件: {file} (干跑模式)")

    try:
        config = load_config(file)
        typer.echo("✓ 配置文件可正常加载")

        errors = validate_config(config)

        if not errors:
            typer.echo("✓ 配置语义验证通过")
        else:
            typer.echo("✗ 配置语义验证失败:")
            for error in errors:
                typer.echo(f"  - {error}")

    except Exception as e:
        typer.echo(f"错误: {e}", err=True)
        raise typer.Exit(1)


if __name__ == "__main__":
    config_import_app()