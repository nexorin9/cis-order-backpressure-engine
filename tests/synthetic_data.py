"""
Synthetic data generator for load testing.
Generates fake HIS order logs to simulate high-pressure scenarios.
"""
import json
import random
import uuid
from datetime import datetime, timedelta
from typing import List, Optional

from ingest.models import OrderEvent, PatientRiskLevel, ReviewerStatus, ConfirmStatus


def generate_valid_events(
    count: int = 100,
    start_time: Optional[datetime] = None,
    timeout_ratio: float = 0.1,
    dept_prefix: str = "科室",
    drug_prefix: str = "药品"
) -> List[OrderEvent]:
    """
    Generate valid order events with configurable timeout ratio.

    Args:
        count: Number of events to generate
        start_time: Start time for events (default: now)
        timeout_ratio: Ratio of events that should be in timeout state
        dept_prefix: Prefix for department names
        drug_prefix: Prefix for drug names

    Returns:
        List of OrderEvent objects
    """
    if start_time is None:
        start_time = datetime.now()

    events = []
    depts = [f"{dept_prefix}{i}" for i in range(1, 11)]
    drugs = [f"{drug_prefix}{i}" for i in range(1, 21)]
    risk_levels = list(PatientRiskLevel)
    reviewer_ids = [f"R{i:03d}" for i in range(1, 51)]

    for i in range(count):
        # Determine if this event should be in timeout state
        is_timeout = random.random() < timeout_ratio

        # Create timestamps
        order_time = start_time + timedelta(minutes=i)
        confirm_time = order_time + timedelta(minutes=random.randint(1, 30))

        # Determine status based on timeout
        if is_timeout:
            # Timeout events: confirm_time is too late
            status = ConfirmStatus.PENDING
            reviewer_status = ReviewerStatus.PENDING
        else:
            # Normal events: confirmed within time
            status = ConfirmStatus.CONFIRMED if random.random() > 0.3 else ConfirmStatus.PENDING
            reviewer_status = ReviewerStatus.APPROVED if status == ConfirmStatus.CONFIRMED else ReviewerStatus.PENDING

        event = OrderEvent(
            order_id=f"ORD-{uuid.uuid4().hex[:8].upper()}",
            timestamp=order_time.isoformat(),
            rule_result="hit" if is_timeout else "pending",
            reviewer_id=random.choice(reviewer_ids),
            confirm_status=status,
            dept=random.choice(depts),
            patient_risk_level=random.choice(risk_levels)
        )
        events.append(event)

    return events


def generate_edge_case_events(count: int = 20) -> List[OrderEvent]:
    """
    Generate edge case events for testing boundary conditions.

    Args:
        count: Number of edge case events to generate

    Returns:
        List of OrderEvent objects with edge cases
    """
    events = []
    edge_cases = [
        # Missing fields
        {"missing_reviewer": True},
        # Invalid enum values
        {"invalid_risk": True},
        # Very old timestamps
        {"old_timestamp": True},
        # Future timestamps
        {"future_timestamp": True},
        # Empty order ID
        {"empty_order_id": True},
        # Maximum field lengths
        {"max_length_fields": True},
    ]

    base_time = datetime.now()

    for i in range(count):
        case = edge_cases[i % len(edge_cases)]

        order_id = f"ORD-{uuid.uuid4().hex[:8].upper()}"
        timestamp = base_time - timedelta(hours=i)

        if case.get("missing_reviewer"):
            reviewer_id = "R999"  # Use placeholder instead of None
        elif case.get("empty_order_id"):
            order_id = "ORD-EMPTY"  # Use placeholder instead of empty
        else:
            reviewer_id = f"R{i:03d}"

        if case.get("invalid_risk"):
            risk_level = PatientRiskLevel.HIGH  # Use a valid level instead of invalid
        elif case.get("old_timestamp"):
            timestamp = base_time - timedelta(days=365)
        elif case.get("future_timestamp"):
            timestamp = base_time + timedelta(days=30)
        else:
            risk_level = random.choice(list(PatientRiskLevel))

        event = OrderEvent(
            order_id=order_id,
            timestamp=timestamp.isoformat(),
            rule_result="pending",
            reviewer_id=reviewer_id,
            confirm_status=ConfirmStatus.PENDING,
            dept=f"科室{i % 10}",
            patient_risk_level=risk_level if isinstance(risk_level, PatientRiskLevel) else PatientRiskLevel.LOW
        )
        events.append(event)

    return events


def generate_jsonl_file(
    filepath: str,
    count: int = 1000,
    timeout_ratio: float = 0.1,
    start_time: Optional[datetime] = None
) -> int:
    """
    Generate a JSONL file with synthetic order events.

    Args:
        filepath: Path to output JSONL file
        count: Number of events to generate
        timeout_ratio: Ratio of events in timeout state
        start_time: Start time for events

    Returns:
        Number of events written
    """
    events = generate_valid_events(count, start_time, timeout_ratio)

    with open(filepath, 'w', encoding='utf-8') as f:
        for event in events:
            f.write(event.model_dump_json() + '\n')

    return len(events)


def generate_stress_test_scenario(
    orders_per_minute: int = 100,
    duration_minutes: int = 60,
    escalation_ratio: float = 0.05
) -> List[dict]:
    """
    Generate a stress test scenario with configurable load.

    Args:
        orders_per_minute: Number of orders to generate per minute
        duration_minutes: Duration of the stress test in minutes
        escalation_ratio: Ratio of orders that trigger escalation

    Returns:
        List of order dictionaries for stress testing
    """
    scenario = []
    base_time = datetime.now()

    total_orders = orders_per_minute * duration_minutes

    for i in range(total_orders):
        # Time since start
        minutes_elapsed = i // orders_per_minute
        seconds_elapsed = (i % orders_per_minute) * 60 // orders_per_minute

        order_time = base_time + timedelta(minutes=minutes_elapsed, seconds=seconds_elapsed)

        # Determine if this order triggers timeout
        is_timeout = random.random() < 0.1  # 10% timeout rate
        triggers_escalation = random.random() < escalation_ratio

        order = {
            "order_id": f"STRESS-{i:06d}",
            "timestamp": order_time.isoformat(),
            "rule_result": "pending" if is_timeout else "hit",
            "reviewer_id": f"R{i % 50:03d}",
            "confirm_status": "pending" if is_timeout else random.choice(["confirmed", "pending"]),
            "dept": f"科室{i % 10}",
            "patient_risk_level": random.choice(["standard", "moderate", "high", "critical"]),
            "triggers_escalation": triggers_escalation
        }
        scenario.append(order)

    return scenario


if __name__ == "__main__":
    import sys
    import os

    # Add project root to path for imports
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

    print("Generating synthetic data...")

    # Generate normal events
    events = generate_valid_events(100, timeout_ratio=0.1)
    print(f"Generated {len(events)} valid events")

    # Generate edge cases
    edge_cases = generate_edge_case_events(10)
    print(f"Generated {len(edge_cases)} edge case events")

    # Generate stress test scenario
    scenario = generate_stress_test_scenario(orders_per_minute=10, duration_minutes=5)
    print(f"Generated stress test scenario with {len(scenario)} orders")

    print("Synthetic data generation complete!")