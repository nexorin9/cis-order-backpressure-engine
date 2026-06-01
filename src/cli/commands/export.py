"""Export commands for audit logs and reports."""
import sys
from pathlib import Path

import typer
from typing import Optional

project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from audit.export import AuditExporter
from audit.query import AuditQuery

export_app = typer.Typer(name="export", help="导出审计日志")


@export_app.command("audit-logs")
def export_audit_logs(
    output: str = typer.Option("audit_export.json", "--output", "-o", help="输出文件路径"),
    format: str = typer.Option("json", "--format", "-f", help="输出格式 (json/csv)"),
    event_type: Optional[str] = typer.Option(None, "--event-type", help="按事件类型过滤"),
    order_id: Optional[str] = typer.Option(None, "--order-id", help="按订单ID过滤"),
    actor: Optional[str] = typer.Option(None, "--actor", help="按操作者过滤"),
    since: Optional[str] = typer.Option(None, "--since", help="起始时间 (ISO格式)"),
    until: Optional[str] = typer.Option(None, "--until", help="结束时间 (ISO格式)"),
):
    """导出审计日志到 JSON 或 CSV 文件."""
    typer.echo(f"导出审计日志到 {output} (格式: {format})...")

    try:
        query = AuditQuery()
        exporter = AuditExporter()

        # Build filters
        filters = {}
        if event_type:
            filters["event_type"] = event_type
        if order_id:
            filters["order_id"] = order_id
        if actor:
            filters["actor"] = actor
        if since:
            filters["since"] = since
        if until:
            filters["until"] = until

        # Query records
        if hasattr(query, 'query'):
            records = query.query(filters=filters, limit=10000)
        else:
            typer.echo("警告: AuditQuery 不支持 query 方法", err=True)
            records = []

        if not records:
            typer.echo("没有找到审计日志记录")
            return

        # Export based on format
        if format == "csv":
            csv_path = output if output.endswith(".csv") else f"{output}.csv"
            exporter.export_to_csv(records, csv_path)
            typer.echo(f"已导出 {len(records)} 条记录到 {csv_path}")
        else:
            json_path = output if output.endswith(".json") else f"{output}.json"
            exporter.export_to_json(records, json_path)
            typer.echo(f"已导出 {len(records)} 条记录到 {json_path}")

    except Exception as e:
        typer.echo(f"错误: 导出失败 - {e}", err=True)
        raise typer.Exit(1)


@export_app.command("policy-config")
def export_policy_config(
    output: str = typer.Option("policy_config.yaml", "--output", "-o", help="输出文件路径"),
    version: Optional[str] = typer.Option(None, "--version", help="导出版本号"),
):
    """导出策略配置到 YAML 文件."""
    typer.echo(f"导出策略配置到 {output}...")

    try:
        from config.loader import load_config
        from config.version import load_version

        if version:
            config = load_version(version)
        else:
            config = load_config()

        import yaml
        with open(output, "w", encoding="utf-8") as f:
            yaml.dump(config, f, allow_unicode=True, default_flow_style=False)

        typer.echo(f"已导出版本到 {output}")

    except Exception as e:
        typer.echo(f"错误: 导出失败 - {e}", err=True)
        raise typer.Exit(1)


@export_app.command("report")
def export_report(
    output: str = typer.Option("audit_report.html", "--output", "-o", help="输出文件路径"),
    format: str = typer.Option("html", "--format", "-f", help="输出格式 (html/pdf)"),
    since: Optional[str] = typer.Option(None, "--since", help="报告起始时间"),
    until: Optional[str] = typer.Option(None, "--until", help="报告结束时间"),
    dept: Optional[str] = typer.Option(None, "--dept", help="按科室过滤"),
):
    """生成并导出审计报告."""
    typer.echo(f"生成审计报告 ({format})...")

    try:
        from audit.report import AuditReportGenerator

        generator = AuditReportGenerator()

        filters = {}
        if since:
            filters["since"] = since
        if until:
            filters["until"] = until
        if dept:
            filters["dept"] = dept

        if format == "pdf":
            pdf_path = output if output.endswith(".pdf") else f"{output}.pdf"
            generator.generate_pdf(filters=filters, output_path=pdf_path)
            typer.echo(f"已生成 PDF 报告: {pdf_path}")
        else:
            html_path = output if output.endswith(".html") else f"{output}.html"
            generator.generate_html(filters=filters, output_path=html_path)
            typer.echo(f"已生成 HTML 报告: {html_path}")

    except Exception as e:
        typer.echo(f"错误: 生成报告失败 - {e}", err=True)
        raise typer.Exit(1)


if __name__ == "__main__":
    export_app()