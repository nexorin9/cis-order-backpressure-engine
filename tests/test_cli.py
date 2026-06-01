"""Tests for CLI commands."""
import pytest
from typer.testing import CliRunner
from cli.main import app

runner = CliRunner()


def test_app_help():
    """Test main app --help."""
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "CIS医嘱闭环反压策略引擎" in result.stdout


def test_query_help():
    """Test query command --help."""
    result = runner.invoke(app, ["query", "--help"])
    assert result.exit_code == 0


def test_export_help():
    """Test export command --help."""
    result = runner.invoke(app, ["export", "--help"])
    assert result.exit_code == 0


def test_config_import_help():
    """Test config-import command --help."""
    result = runner.invoke(app, ["config-import", "--help"])
    assert result.exit_code == 0


def test_config_export_help():
    """Test config-export command --help."""
    result = runner.invoke(app, ["config-export", "--help"])
    assert result.exit_code == 0


def test_version_cmd():
    """Test version command."""
    result = runner.invoke(app, ["version-cmd"])
    assert result.exit_code == 0
    assert "cis-order-backpressure-engine" in result.stdout


def test_query_timeout_orders():
    """Test query timeout-orders command."""
    result = runner.invoke(app, ["query", "timeout-orders"])
    assert result.exit_code == 0


def test_query_queue_stats():
    """Test query queue-stats command."""
    result = runner.invoke(app, ["query", "queue-stats"])
    assert result.exit_code == 0


def test_config_import_validate():
    """Test config-import validate command."""
    result = runner.invoke(app, ["config-import", "validate", "config.yaml"])
    # May fail if file doesn't exist or is invalid, but shouldn't crash
    assert result.exit_code in [0, 1]


def test_config_export_list():
    """Test config-export list command."""
    result = runner.invoke(app, ["config-export", "list"])
    # May return 1 if no versions saved yet, but shouldn't crash
    assert result.exit_code in [0, 1]


def test_status_report_help():
    """Test status-report command --help."""
    result = runner.invoke(app, ["status-report", "--help"])
    assert result.exit_code == 0


def test_status_report_queue():
    """Test status-report queue command."""
    result = runner.invoke(app, ["status-report", "queue"])
    assert result.exit_code == 0


def test_status_report_queue_json():
    """Test status-report queue --format json command."""
    result = runner.invoke(app, ["status-report", "queue", "--format", "json"])
    assert result.exit_code == 0


def test_status_report_full():
    """Test status-report full command."""
    result = runner.invoke(app, ["status-report", "full"])
    assert result.exit_code == 0


def test_notify_help():
    """Test notify command --help."""
    result = runner.invoke(app, ["notify", "--help"])
    assert result.exit_code == 0


def test_dry_run_help():
    """Test dry-run command --help."""
    result = runner.invoke(app, ["dry-run", "--help"])
    assert result.exit_code == 0


def test_dry_run_queue():
    """Test dry-run queue command."""
    result = runner.invoke(app, ["dry-run", "queue"])
    assert result.exit_code == 0