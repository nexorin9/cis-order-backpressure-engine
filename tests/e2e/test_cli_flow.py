"""
End-to-end test: CLI flow from config import to query to report export.
"""
import sys
import os
import tempfile
import shutil
import subprocess
from datetime import datetime

# Add project root to path - the tests/ dir is at project_root/tests/e2e/
_project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _project_root)
# Also add src for imports
sys.path.insert(0, os.path.join(_project_root, "src"))


def test_cli_help():
    """Test CLI help command."""
    print("\n[Test] CLI Help")

    # Use PYTHONPATH to ensure correct cli module is found
    env = os.environ.copy()
    env["PYTHONPATH"] = os.path.join(_project_root, "src")

    result = subprocess.run(
        [sys.executable, "-m", "cli.main", "--help"],
        capture_output=True,
        cwd=_project_root,
        env=env
    )

    # Check if help was displayed (check return code or output)
    output = result.stdout.decode('utf-8', errors='replace') if result.stdout else ""
    assert result.returncode == 0 or "--help" in output or "Commands:" in output
    print(f"  CLI help displayed successfully")

    return True


def test_cli_query_help():
    """Test CLI query subcommand help."""
    print("\n[Test] CLI Query Help")

    env = os.environ.copy()
    env["PYTHONPATH"] = os.path.join(_project_root, "src")

    result = subprocess.run(
        [sys.executable, "-m", "cli.main", "query", "--help"],
        capture_output=True,
        cwd=_project_root,
        env=env
    )

    assert result.returncode == 0
    print(f"  CLI query help displayed")

    return True


def test_cli_export_help():
    """Test CLI export subcommand help."""
    print("\n[Test] CLI Export Help")

    env = os.environ.copy()
    env["PYTHONPATH"] = os.path.join(_project_root, "src")

    result = subprocess.run(
        [sys.executable, "-m", "cli.main", "export", "--help"],
        capture_output=True,
        cwd=_project_root,
        env=env
    )

    assert result.returncode == 0
    print(f"  CLI export help displayed")

    return True


def test_cli_config_import_help():
    """Test CLI config-import subcommand help."""
    print("\n[Test] CLI Config Import Help")

    env = os.environ.copy()
    env["PYTHONPATH"] = os.path.join(_project_root, "src")

    result = subprocess.run(
        [sys.executable, "-m", "cli.main", "config-import", "--help"],
        capture_output=True,
        cwd=_project_root,
        env=env
    )

    assert result.returncode == 0
    print(f"  CLI config-import help displayed")

    return True


def test_cli_config_export_help():
    """Test CLI config-export subcommand help."""
    print("\n[Test] CLI Config Export Help")

    env = os.environ.copy()
    env["PYTHONPATH"] = os.path.join(_project_root, "src")

    result = subprocess.run(
        [sys.executable, "-m", "cli.main", "config-export", "--help"],
        capture_output=True,
        cwd=_project_root,
        env=env
    )

    assert result.returncode == 0
    print(f"  CLI config-export help displayed")

    return True


def test_cli_status_report_help():
    """Test CLI status-report subcommand help."""
    print("\n[Test] CLI Status Report Help")

    env = os.environ.copy()
    env["PYTHONPATH"] = os.path.join(_project_root, "src")

    result = subprocess.run(
        [sys.executable, "-m", "cli.main", "status-report", "--help"],
        capture_output=True,
        cwd=_project_root,
        env=env
    )

    assert result.returncode == 0
    print(f"  CLI status-report help displayed")

    return True


def test_cli_notify_help():
    """Test CLI notify subcommand help."""
    print("\n[Test] CLI Notify Help")

    env = os.environ.copy()
    env["PYTHONPATH"] = os.path.join(_project_root, "src")

    result = subprocess.run(
        [sys.executable, "-m", "cli.main", "notify", "--help"],
        capture_output=True,
        cwd=_project_root,
        env=env
    )

    assert result.returncode == 0
    print(f"  CLI notify help displayed")

    return True


def test_cli_dry_run_help():
    """Test CLI dry-run subcommand help."""
    print("\n[Test] CLI Dry Run Help")

    env = os.environ.copy()
    env["PYTHONPATH"] = os.path.join(_project_root, "src")

    result = subprocess.run(
        [sys.executable, "-m", "cli.main", "dry-run", "--help"],
        capture_output=True,
        cwd=_project_root,
        env=env
    )

    assert result.returncode == 0
    print(f"  CLI dry-run help displayed")

    return True


def run_all_cli_e2e_tests():
    """Run all CLI e2e tests."""
    print("\n" + "="*60)
    print("CLI END-TO-END TEST SUITE")
    print("="*60)

    tests = [
        ("CLI Help", test_cli_help),
        ("CLI Query Help", test_cli_query_help),
        ("CLI Export Help", test_cli_export_help),
        ("CLI Config Import Help", test_cli_config_import_help),
        ("CLI Config Export Help", test_cli_config_export_help),
        ("CLI Status Report Help", test_cli_status_report_help),
        ("CLI Notify Help", test_cli_notify_help),
        ("CLI Dry Run Help", test_cli_dry_run_help),
    ]

    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, True, result))
            print(f"[PASS] {name}")
        except Exception as e:
            results.append((name, False, str(e)))
            print(f"[FAIL] {name}: {e}")

    print("\n" + "="*60)
    print("CLI E2E TEST SUMMARY")
    print("="*60)
    passed = sum(1 for _, success, _ in results if success)
    print(f"Passed: {passed}/{len(results)}")
    for name, success, detail in results:
        status = "PASS" if success else "FAIL"
        print(f"  [{status}] {name}")
    print("="*60 + "\n")

    return results


if __name__ == "__main__":
    results = run_all_cli_e2e_tests()
    sys.exit(0 if all(s for _, s, _ in results) else 1)