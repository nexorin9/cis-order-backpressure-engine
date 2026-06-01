"""
Load test script for the CIS order backpressure engine.
Tests system behavior under high load conditions.
"""
import sys
import os
import time
import threading
import statistics
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Tuple

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.queue import TimeoutPriorityQueue
from engine.strategy import StrategyExecutor, EngineCore
from engine.scheduler import Scheduler
from audit.writer import AuditWriter
from audit.fields import EventType


class LoadTestResult:
    def __init__(self):
        self.total_requests = 0
        self.successful_requests = 0
        self.failed_requests = 0
        self.response_times: List[float] = []
        self.start_time = None
        self.end_time = None
        self.errors: List[str] = []

    @property
    def duration(self) -> float:
        if self.end_time and self.start_time:
            return self.end_time - self.start_time
        return 0.0

    @property
    def throughput(self) -> float:
        if self.duration > 0:
            return self.total_requests / self.duration
        return 0.0

    @property
    def avg_response_time(self) -> float:
        if self.response_times:
            return statistics.mean(self.response_times)
        return 0.0

    @property
    def p95_response_time(self) -> float:
        if len(self.response_times) >= 20:
            sorted_times = sorted(self.response_times)
            idx = int(len(sorted_times) * 0.95)
            return sorted_times[idx]
        return 0.0


def simulate_order_processing(order_id: str, queue: TimeoutPriorityQueue, executor: StrategyExecutor) -> Tuple[bool, float]:
    """
    Simulate processing a single order through the queue.

    Returns:
        Tuple of (success, response_time)
    """
    start = time.time()
    try:
        # Create a mock order
        order = {
            "order_id": order_id,
            "timestamp": datetime.now().isoformat(),
            "rule_result": "timeout",
            "reviewer_id": "R001",
            "confirm_status": "pending",
            "dept": "test_dept",
            "patient_risk_level": "high"
        }

        # Add to queue
        priority_score = 100
        queue.add(order, priority_score)

        # Simulate processing
        time.sleep(0.001)  # 1ms simulated work

        # Remove from queue
        queue.remove(order_id)

        elapsed = time.time() - start
        return True, elapsed

    except Exception as e:
        elapsed = time.time() - start
        return False, elapsed


def run_queue_load_test(num_orders: int = 1000, num_threads: int = 10) -> LoadTestResult:
    """
    Run load test on the timeout queue.

    Args:
        num_orders: Number of orders to process
        num_threads: Number of concurrent threads

    Returns:
        LoadTestResult with test metrics
    """
    result = LoadTestResult()
    queue = TimeoutPriorityQueue()
    executor = StrategyExecutor(None, None)  # Mock executor

    result.start_time = time.time()

    with ThreadPoolExecutor(max_workers=num_threads) as executor:
        futures = []
        for i in range(num_orders):
            order_id = f"LOAD-{i:06d}"
            future = executor.submit(simulate_order_processing, order_id, queue, executor)
            futures.append(future)

        for future in as_completed(futures):
            result.total_requests += 1
            success, response_time = future.result()
            result.response_times.append(response_time)

            if success:
                result.successful_requests += 1
            else:
                result.failed_requests += 1

    result.end_time = time.time()

    return result


def run_audit_write_load_test(num_events: int = 10000) -> LoadTestResult:
    """
    Run load test on the audit writer.

    Args:
        num_events: Number of audit events to write

    Returns:
        LoadTestResult with test metrics
    """
    result = LoadTestResult()
    writer = AuditWriter(base_dir="/tmp/audit_load_test")

    result.start_time = time.time()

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

        try:
            writer.append(event)
            result.successful_requests += 1
        except Exception as e:
            result.failed_requests += 1
            result.errors.append(str(e))

        result.total_requests += 1

        if i % 100 == 0:
            time.sleep(0.01)  # Small delay every 100 events

    result.end_time = time.time()

    # Cleanup
    import shutil
    try:
        shutil.rmtree("/tmp/audit_load_test")
    except:
        pass

    return result


def run_concurrent_queue_operations(
    num_operations: int = 1000,
    num_threads: int = 20
) -> Dict:
    """
    Test concurrent queue operations (add + remove in parallel).

    Returns:
        Dictionary with test results
    """
    queue = TimeoutPriorityQueue()
    results = {
        "adds": 0,
        "removes": 0,
        "add_failures": 0,
        "remove_failures": 0,
        "avg_add_time": [],
        "avg_remove_time": []
    }

    def add_orders(start_id: int, count: int):
        for i in range(count):
            order_id = f"CONCURRENT-{start_id + i:06d}"
            start = time.time()
            try:
                queue.add({"order_id": order_id}, 100)
                results["adds"] += 1
                results["avg_add_time"].append(time.time() - start)
            except Exception:
                results["add_failures"] += 1

    def remove_orders(start_id: int, count: int):
        for i in range(count):
            order_id = f"CONCURRENT-{start_id + i:06d}"
            start = time.time()
            try:
                queue.remove(order_id)
                results["removes"] += 1
                results["avg_remove_time"].append(time.time() - start)
            except Exception:
                results["remove_failures"] += 1

    threads = []
    ops_per_thread = num_operations // (num_threads * 2)

    # Create add threads
    for t in range(num_threads):
        thread = threading.Thread(target=add_orders, args=(t * ops_per_thread, ops_per_thread))
        threads.append(thread)

    # Create remove threads (offset by half to allow some adds to complete first)
    for t in range(num_threads):
        thread = threading.Thread(target=remove_orders, args=(t * ops_per_thread + ops_per_thread, ops_per_thread))
        threads.append(thread)

    start = time.time()
    for t in threads:
        t.start()

    for t in threads:
        t.join()

    duration = time.time() - start

    return {
        "duration": duration,
        "total_operations": results["adds"] + results["removes"],
        "throughput": (results["adds"] + results["removes"]) / duration if duration > 0 else 0,
        "adds": results["adds"],
        "removes": results["removes"],
        "add_failures": results["add_failures"],
        "remove_failures": results["remove_failures"],
        "avg_add_time": statistics.mean(results["avg_add_time"]) if results["avg_add_time"] else 0,
        "avg_remove_time": statistics.mean(results["avg_remove_time"]) if results["avg_remove_time"] else 0
    }


def print_load_test_results(result: LoadTestResult, test_name: str):
    """Print load test results in a formatted way."""
    print(f"\n{'='*60}")
    print(f"Load Test: {test_name}")
    print(f"{'='*60}")
    print(f"Duration:          {result.duration:.2f}s")
    print(f"Total Requests:    {result.total_requests}")
    print(f"Successful:        {result.successful_requests}")
    print(f"Failed:            {result.failed_requests}")
    print(f"Throughput:        {result.throughput:.2f} req/s")
    print(f"Avg Response:      {result.avg_response_time*1000:.2f}ms")
    print(f"P95 Response:      {result.p95_response_time*1000:.2f}ms")
    if result.errors:
        print(f"Errors:            {len(result.errors)}")
        for err in result.errors[:5]:
            print(f"  - {err}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    print("Starting load tests...")

    # Test 1: Queue load test
    print("\n[Test 1] Queue Load Test (1000 orders, 10 threads)")
    queue_result = run_queue_load_test(num_orders=1000, num_threads=10)
    print_load_test_results(queue_result, "Timeout Queue")

    # Test 2: Concurrent queue operations
    print("\n[Test 2] Concurrent Queue Operations (1000 ops, 20 threads)")
    concurrent_result = run_concurrent_queue_operations(num_operations=1000, num_threads=20)
    print(f"\n{'='*60}")
    print(f"Load Test: Concurrent Queue Operations")
    print(f"{'='*60}")
    print(f"Duration:          {concurrent_result['duration']:.2f}s")
    print(f"Total Ops:         {concurrent_result['total_operations']}")
    print(f"Throughput:        {concurrent_result['throughput']:.2f} ops/s")
    print(f"Adds:              {concurrent_result['adds']}")
    print(f"Removes:           {concurrent_result['removes']}")
    print(f"Add Failures:      {concurrent_result['add_failures']}")
    print(f"Remove Failures:   {concurrent_result['remove_failures']}")
    print(f"Avg Add Time:      {concurrent_result['avg_add_time']*1000:.3f}ms")
    print(f"Avg Remove Time:   {concurrent_result['avg_remove_time']*1000:.3f}ms")
    print(f"{'='*60}\n")

    # Test 3: Audit writer load test
    print("\n[Test 3] Audit Writer Load Test (10000 events)")
    audit_result = run_audit_write_load_test(num_events=10000)
    print_load_test_results(audit_result, "Audit Writer")

    print("\nLoad tests complete!")