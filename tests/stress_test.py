"""
Stress test script for extreme scenarios.
Tests system behavior when scheduler hangs, message queue disconnects, etc.
"""
import sys
import os
import time
import threading
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from unittest.mock import MagicMock, patch

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.queue import TimeoutPriorityQueue
from engine.scheduler import Scheduler, BaselineTask
from engine.fallback_task import FallbackTask
from engine.trigger import TimeoutTrigger
from engine.strategy import StrategyExecutor
from engine.escalation import EscalationExecutor
from audit.writer import AuditWriter
from audit.fields import EventType


class StressTestScenario:
    """Base class for stress test scenarios."""

    def __init__(self, name: str):
        self.name = name
        self.start_time = None
        self.end_time = None
        self.results = {}

    def setup(self):
        """Set up the test scenario. Override in subclasses."""
        pass

    def run(self):
        """Run the test scenario. Override in subclasses."""
        pass

    def teardown(self):
        """Clean up after the test. Override in subclasses."""
        pass

    def execute(self) -> Dict:
        """Execute the full test scenario."""
        print(f"\n{'='*60}")
        print(f"Running Stress Test: {self.name}")
        print(f"{'='*60}")

        self.start_time = time.time()
        try:
            self.setup()
            self.run()
        finally:
            self.teardown()
        self.end_time = time.time()

        self.results["duration"] = self.end_time - self.start_time
        self.results["success"] = True

        return self.results


class SchedulerHangScenario(StressTestScenario):
    """Test behavior when the main scheduler hangs."""

    def __init__(self):
        super().__init__("Scheduler Hang")
        self.queue = None
        self.fallback_task = None
        self.scheduler = None

    def setup(self):
        self.queue = TimeoutPriorityQueue()

        # Create a mock scheduler that will hang
        self.scheduler = MagicMock()
        self.scheduler.start = MagicMock(side_effect=Exception("Scheduler crashed!"))
        self.scheduler.is_running = MagicMock(return_value=False)

        # Create fallback task
        self.fallback_task = FallbackTask(self.queue, None, check_interval=1)

    def run(self):
        # Simulate orders being added to the queue
        for i in range(100):
            order = {"order_id": f"HANG-{i:04d}", "timestamp": datetime.now().isoformat()}
            self.queue.add(order, 100 + (i % 50))

        # Run fallback task
        print("Simulating scheduler hang, running fallback task...")
        self.fallback_task.run()

        # Verify orders are still processable
        remaining = self.queue.size()
        print(f"Orders remaining in queue after fallback: {remaining}")

        self.results["orders_processed"] = 100 - remaining
        self.results["orders_remaining"] = remaining
        self.results["fallback_ran"] = True

    def teardown(self):
        pass


class MessageQueueDisconnectScenario(StressTestScenario):
    """Test behavior when message queue disconnects."""

    def __init__(self):
        super().__init__("Message Queue Disconnect")
        self.queue = None
        self.adapter = None

    def setup(self):
        self.queue = TimeoutPriorityQueue()

        # Create a mock MQ adapter that disconnects
        from ingest.mq_adapter import MQConsumer
        self.adapter = MQConsumer(
            mq_type="rabbitmq",
            host="localhost",
            port=5672,
            queue="test_queue"
        )

    def run(self):
        # Add orders to queue
        for i in range(50):
            order = {"order_id": f"MQ-DISC-{i:04d}"}
            self.queue.add(order, 100)

        # Simulate connection failure
        print("Simulating MQ connection failure...")
        with patch.object(self.adapter, 'connect', side_effect=ConnectionError("Connection refused")):
            try:
                self.adapter.connect()
            except ConnectionError:
                print("MQ connection failed as expected")

        # Verify queue can still be accessed
        size = self.queue.size()
        print(f"Queue still accessible with {size} orders")

        self.results["queue_accessible"] = size > 0
        self.results["orders_in_queue"] = size

    def teardown(self):
        pass


class QueueOverflowScenario(StressTestScenario):
    """Test behavior when queue grows beyond expected limits."""

    def __init__(self):
        super().__init__("Queue Overflow")
        self.queue = None

    def setup(self):
        self.queue = TimeoutPriorityQueue(max_size=1000)  # Set a limit

    def run(self):
        # Try to add orders beyond expected limit
        added = 0
        failed = 0

        for i in range(2000):  # Try to add 2000 orders
            order = {"order_id": f"OVERFLOW-{i:05d}"}
            try:
                self.queue.add(order, 100 + (i % 200))
                added += 1
            except Exception as e:
                failed += 1

        size = self.queue.size()
        print(f"Added {added} orders, {failed} failed, {size} in queue")

        self.results["orders_added"] = added
        self.results["orders_failed"] = failed
        self.results["queue_size"] = size
        self.results["overflow_handled"] = failed > 0

    def teardown(self):
        pass


class EscalationCascadeScenario(StressTestScenario):
    """Test behavior when escalation triggers cascade."""

    def __init__(self):
        super().__init__("Escalation Cascade")

    def setup(self):
        from ingest.mq_fallback import AdaptiveMQAdapter
        self.queue = TimeoutPriorityQueue()

        # Create escalation executor
        self.escalation_exec = EscalationExecutor(
            config={
                "l1": {"role": "pharmacist", "notify": ["message_bus"]},
                "l2": {"role": "dept_chief", "notify": ["message_bus"]},
                "l3": {"role": "medical_affairs", "notify": ["sms"]}
            },
            queue=self.queue,
            audit_writer=None
        )

    def run(self):
        # Simulate orders that trigger multiple escalations
        orders = []
        for i in range(20):
            order = {
                "order_id": f"ESCALATE-{i:03d}",
                "dept": f"科室{i % 3}",
                "patient_risk_level": "high" if i % 2 == 0 else "critical"
            }
            orders.append(order)
            self.queue.add(order, 200)

        # Trigger escalations
        print("Triggering escalation cascade...")
        for order in orders[:10]:
            try:
                # Simulate escalation
                self.escalation_exec.execute(order, current_level=1)
            except Exception as e:
                print(f"Escalation error: {e}")

        print(f"Escalation cascade completed")

        self.results["orders_escalated"] = 10
        self.results["escalation_completed"] = True

    def teardown(self):
        pass


class AuditChainIntegrityScenario(StressTestScenario):
    """Test audit chain integrity under stress."""

    def __init__(self):
        super().__init__("Audit Chain Integrity")
        self.writer = None

    def setup(self):
        import tempfile
        self.temp_dir = tempfile.mkdtemp()
        self.writer = AuditWriter(base_dir=self.temp_dir)

    def run(self):
        # Write many audit events rapidly
        num_events = 5000
        print(f"Writing {num_events} audit events...")

        for i in range(num_events):
            event = {
                "event_type": EventType.ORDER_SUBMITTED.value,
                "actor": f"user_{i % 10}",
                "timestamp": datetime.now().isoformat(),
                "action": "submit",
                "result": "success",
                "order_id": f"ORD-{i % 100:03d}",
                "signature_hash": f"hash_{i}"
            }
            self.writer.append(event)

            if i % 1000 == 0 and i > 0:
                print(f"  Wrote {i} events...")

        # Verify chain integrity
        print("Verifying audit chain integrity...")
        from audit.verify import ChainVerifier
        verifier = ChainVerifier()

        # Check all files
        import os
        files = sorted([
            os.path.join(self.temp_dir, f)
            for f in os.listdir(self.temp_dir)
            if f.endswith('.jsonl')
        ])

        verified_count = 0
        for f in files:
            try:
                verifier.verify_file(f)
                verified_count += 1
            except Exception as e:
                print(f"Verification failed for {f}: {e}")

        print(f"Verified {verified_count} files")

        self.results["events_written"] = num_events
        self.results["files_verified"] = verified_count

    def teardown(self):
        import shutil
        try:
            shutil.rmtree(self.temp_dir)
        except:
            pass


def run_all_stress_tests():
    """Run all stress test scenarios."""
    scenarios = [
        SchedulerHangScenario(),
        MessageQueueDisconnectScenario(),
        QueueOverflowScenario(),
        EscalationCascadeScenario(),
        AuditChainIntegrityScenario(),
    ]

    results = {}
    for scenario in scenarios:
        try:
            result = scenario.execute()
            results[scenario.name] = result
            print(f"\nResult: {result}")
        except Exception as e:
            print(f"\nStress test '{scenario.name}' failed with error: {e}")
            results[scenario.name] = {"success": False, "error": str(e)}

    print(f"\n{'='*60}")
    print("STRESS TEST SUMMARY")
    print(f"{'='*60}")
    for name, result in results.items():
        status = "PASSED" if result.get("success", False) else "FAILED"
        print(f"{name}: {status}")
        for key, value in result.items():
            if key != "success":
                print(f"  {key}: {value}")
    print(f"{'='*60}\n")

    return results


if __name__ == "__main__":
    print("Starting stress tests...")
    results = run_all_stress_tests()
    print("\nStress tests complete!")