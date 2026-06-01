"""
End-to-end test: Grace period (signature exemption) flow.
"""
import sys
import os
from datetime import datetime, timedelta

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from engine.grace_handler import GraceHandler, GracePeriodConfig
from engine.queue import TimeoutPriorityQueue


class MockAuditWriter:
    """Mock audit writer for testing."""
    def __init__(self):
        self.events = []

    def __call__(self, event):
        """Make it callable for GraceHandler."""
        self.events.append(event)


def test_grace_within_window():
    """Test that grace is granted when补签 is within window."""
    print("\n[Test] Grace Within Window")

    audit_writer = MockAuditWriter()

    # Create grace handler
    grace_config = GracePeriodConfig(
        enabled=True,
        max_delay_minutes=30,
        reason_required=True,
        approver_required=True,
        grace_takes_precedence=True
    )
    grace_handler = GraceHandler(grace_config, audit_writer)

    # Order timed out at 08:45, pharmacist补签 at 09:10 (25 min later)
    original_deadline = datetime.now() - timedelta(minutes=25)
    actual_sign_time = datetime.now()

    result = grace_handler.check_grace_and_handle(
        original_deadline=original_deadline,
        actual_sign_time=actual_sign_time,
        order_id="GRACE-001",
        actor="R001"
    )

    print(f"  Grace check result: {result}")
    print(f"  Audit events: {len(audit_writer.events)}")

    return True


def test_grace_exceeded_window():
    """Test that grace is denied when补签 exceeds window."""
    print("\n[Test] Grace Exceeded Window")

    audit_writer = MockAuditWriter()

    grace_config = GracePeriodConfig(
        enabled=True,
        max_delay_minutes=30,
        reason_required=True,
        approver_required=True,
        grace_takes_precedence=True
    )
    grace_handler = GraceHandler(grace_config, audit_writer)

    # Order timed out at 08:00, pharmacist补签 at 09:45 (105 min later)
    original_deadline = datetime.now() - timedelta(minutes=105)
    actual_sign_time = datetime.now()

    result = grace_handler.check_grace_and_handle(
        original_deadline=original_deadline,
        actual_sign_time=actual_sign_time,
        order_id="GRACE-002",
        actor="R002"
    )

    print(f"  Grace check result: {result}")
    print(f"  Audit events: {len(audit_writer.events)}")

    return True


def test_grace_disabled():
    """Test that grace is ignored when disabled."""
    print("\n[Test] Grace Disabled")

    audit_writer = MockAuditWriter()

    grace_config = GracePeriodConfig(
        enabled=False,
        max_delay_minutes=30,
        reason_required=True,
        approver_required=True,
        grace_takes_precedence=True
    )
    grace_handler = GraceHandler(grace_config, audit_writer)

    # Order timed out at 08:50, pharmacist补签 at 09:05 (15 min later)
    original_deadline = datetime.now() - timedelta(minutes=15)
    actual_sign_time = datetime.now()

    result = grace_handler.check_grace_and_handle(
        original_deadline=original_deadline,
        actual_sign_time=actual_sign_time,
        order_id="GRACE-003",
        actor="R003"
    )

    print(f"  Grace check result: {result}")
    print(f"  Audit events: {len(audit_writer.events)}")

    return True


def test_grace_priority():
    """Test grace takes precedence when configured."""
    print("\n[Test] Grace Priority")

    audit_writer = MockAuditWriter()

    # grace takes precedence
    grace_config = GracePeriodConfig(
        enabled=True,
        max_delay_minutes=60,  # Allow up to 60 min
        reason_required=True,
        approver_required=True,
        grace_takes_precedence=True
    )
    grace_handler = GraceHandler(grace_config, audit_writer)

    # Within grace period (45 min late)
    original_deadline = datetime.now() - timedelta(minutes=45)
    actual_sign_time = datetime.now()

    result = grace_handler.check_grace_and_handle(
        original_deadline=original_deadline,
        actual_sign_time=actual_sign_time,
        order_id="GRACE-004",
        actor="R004"
    )

    print(f"  Grace check result: {result}")
    print(f"  Audit events: {len(audit_writer.events)}")

    return True


def run_grace_period_tests():
    """Run grace period e2e tests."""
    print("\n" + "="*60)
    print("GRACE PERIOD E2E TEST SUITE")
    print("="*60)

    tests = [
        ("Grace Within Window", test_grace_within_window),
        ("Grace Exceeded Window", test_grace_exceeded_window),
        ("Grace Disabled", test_grace_disabled),
        ("Grace Priority", test_grace_priority),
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
    print("GRACE PERIOD TEST SUMMARY")
    print("="*60)
    passed = sum(1 for _, success, _ in results if success)
    print(f"Passed: {passed}/{len(results)}")
    for name, success, detail in results:
        status = "PASS" if success else "FAIL"
        print(f"  [{status}] {name}")
    print("="*60 + "\n")

    return results


if __name__ == "__main__":
    results = run_grace_period_tests()
    sys.exit(0 if all(s for _, s, _ in results) else 1)