"""CLI entry point for cis-order-backpressure-engine."""
import sys
from pathlib import Path

# Add project root/src to path
project_root = Path(__file__).parent.parent.parent
src_path = project_root / "src"
sys.path.insert(0, str(src_path))
sys.path.insert(0, str(project_root))

import typer  # noqa: E402

from cli.commands.query import query_app  # noqa: E402
from cli.commands.export import export_app  # noqa: E402
from cli.commands.config_import import config_import_app  # noqa: E402
from cli.commands.config_export import config_export_app  # noqa: E402
from cli.commands.status_report import status_report_app  # noqa: E402
from cli.commands.notify import notify_app  # noqa: E402
from cli.commands.dry_run import dry_run_app  # noqa: E402

__version__ = "0.1.0"

app = typer.Typer(
    name="cis-order-backpressure-engine",
    help="CIS医嘱闭环反压策略引擎 - CLI工具",
)

app.add_typer(query_app, name="query")
app.add_typer(export_app, name="export")
app.add_typer(config_import_app, name="config-import")
app.add_typer(config_export_app, name="config-export")
app.add_typer(status_report_app, name="status-report")
app.add_typer(notify_app, name="notify")
app.add_typer(dry_run_app, name="dry-run")


@app.command()
def version_cmd():
    """显示版本信息."""
    typer.echo(f"cis-order-backpressure-engine {__version__}")


if __name__ == "__main__":
    app()