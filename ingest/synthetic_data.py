"""Synthetic data generator for testing HIS order event ingestion.

Generates valid and edge-case order events for local testing.
"""

import json
import random
from datetime import datetime, timedelta
from typing import Iterator, List, Optional

from .models import ConfirmStatus, PatientRiskLevel, OrderEvent


# Sample data pools for realistic generation
DEPARTMENTS = ["CARDIO", "NEURO", "ICU", "PEDIA", "SURG", "ONCO", "ER", "ORTHO"]
DRUG_CODES = [f"DRUG_{chr(65+i)}{random.randint(100,999):03d}" for i in range(10)]
DRUG_NAMES = [
    "某抗生素", "某降压药", "某止痛药", "某抗凝药", "某利尿剂",
    "某激素", "某免疫抑制剂", "某化疗药", "某镇静剂", "某输液"
]
ORDER_TYPES = ["normal", "urgent", "stat", "prn", "chronic"]
REVIEWER_IDS = [f"PHARM_{i:03d}" for i in range(1, 21)]


def generate_timestamp(
    base_time: Optional[datetime] = None,
    offset_minutes: int = 0
) -> str:
    """Generate ISO format timestamp.

    Args:
        base_time: Base datetime (default: now)
        offset_minutes: Offset in minutes from base_time

    Returns:
        ISO format timestamp string
    """
    if base_time is None:
        base_time = datetime.now()
    dt = base_time + timedelta(minutes=offset_minutes)
    return dt.isoformat()


def generate_order_event(
    order_id: Optional[str] = None,
    timestamp: Optional[datetime] = None,
    rule_result: str = "hit",
    confirm_status: ConfirmStatus = ConfirmStatus.PENDING,
    dept: Optional[str] = None,
    patient_risk_level: PatientRiskLevel = PatientRiskLevel.MEDIUM,
    drug_code: Optional[str] = None,
    drug_name: Optional[str] = None,
    order_type: Optional[str] = None,
    reviewer_id: Optional[str] = None,
    offset_minutes: int = 0
) -> OrderEvent:
    """Generate a single synthetic order event.

    Args:
        order_id: Custom order ID (auto-generated if None)
        timestamp: Event timestamp (auto-generated if None)
        rule_result: Rule matching result
        confirm_status: Confirmation status
        dept: Department code
        patient_risk_level: Patient risk level
        drug_code: Drug code
        drug_name: Drug name
        order_type: Order type
        reviewer_id: Reviewer ID
        offset_minutes: Timestamp offset from base

    Returns:
        OrderEvent object
    """
    if timestamp is None:
        timestamp = datetime.now() + timedelta(minutes=offset_minutes)

    return OrderEvent(
        order_id=order_id or f"ORD{timestamp.strftime('%Y%m%d')}{random.randint(1000,9999):04d}",
        timestamp=timestamp,
        rule_result=rule_result,
        reviewer_id=reviewer_id or random.choice(REVIEWER_IDS),
        confirm_status=confirm_status,
        dept=dept or random.choice(DEPARTMENTS),
        patient_risk_level=patient_risk_level,
        drug_code=drug_code or random.choice(DRUG_CODES),
        drug_name=drug_name or random.choice(DRUG_NAMES),
        order_type=order_type or random.choice(ORDER_TYPES),
    )


def generate_valid_events(
    count: int = 100,
    base_time: Optional[datetime] = None,
    timeout_rate: float = 0.1
) -> List[OrderEvent]:
    """Generate a batch of valid order events.

    Args:
        count: Number of events to generate
        base_time: Base timestamp for events
        timeout_rate: Proportion of events that should timeout (0.0-1.0)

    Returns:
        List of OrderEvent objects
    """
    if base_time is None:
        base_time = datetime.now()

    events = []
    for i in range(count):
        is_timeout = random.random() < timeout_rate
        status = ConfirmStatus.TIMEOUT if is_timeout else ConfirmStatus.PENDING
        event = generate_order_event(
            timestamp=base_time + timedelta(minutes=i),
            rule_result="hit",
            confirm_status=status,
            offset_minutes=i
        )
        events.append(event)

    return events


def generate_edge_case_events() -> List[OrderEvent]:
    """Generate edge case events for testing validation.

    Returns:
        List of OrderEvent objects with boundary conditions
    """
    now = datetime.now()
    return [
        # Normal event
        generate_order_event(
            order_id="EDGE_NORMAL_001",
            timestamp=now,
            rule_result="hit",
            confirm_status=ConfirmStatus.PENDING,
            dept="CARDIO",
            patient_risk_level=PatientRiskLevel.HIGH,
        ),
        # Critical risk level
        generate_order_event(
            order_id="EDGE_CRITICAL_001",
            timestamp=now - timedelta(minutes=5),
            rule_result="hit",
            confirm_status=ConfirmStatus.PENDING,
            dept="ICU",
            patient_risk_level=PatientRiskLevel.CRITICAL,
        ),
        # Low risk level
        generate_order_event(
            order_id="EDGE_LOW_001",
            timestamp=now - timedelta(minutes=10),
            rule_result="pass",
            confirm_status=ConfirmStatus.CONFIRMED,
            dept="PEDIA",
            patient_risk_level=PatientRiskLevel.LOW,
        ),
        # Already confirmed
        generate_order_event(
            order_id="EDGE_CONFIRMED_001",
            timestamp=now - timedelta(minutes=15),
            rule_result="hit",
            confirm_status=ConfirmStatus.CONFIRMED,
            dept="SURG",
            patient_risk_level=PatientRiskLevel.MEDIUM,
        ),
        # Already exempted
        generate_order_event(
            order_id="EDGE_EXEMPTED_001",
            timestamp=now - timedelta(minutes=20),
            rule_result="hit",
            confirm_status=ConfirmStatus.EXEMPTED,
            dept="NEURO",
            patient_risk_level=PatientRiskLevel.HIGH,
        ),
    ]


def events_to_jsonl(events: List[OrderEvent]) -> Iterator[str]:
    """Convert OrderEvent objects to JSONL lines.

    Args:
        events: List of OrderEvent objects

    Yields:
        JSONL line strings
    """
    for event in events:
        yield event.model_dump_json()


def generate_jsonl_file(
    file_path: str,
    count: int = 100,
    base_time: Optional[datetime] = None,
    timeout_rate: float = 0.1
) -> None:
    """Generate a JSONL file with synthetic order events.

    Args:
        file_path: Output file path
        count: Number of events to generate
        base_time: Base timestamp for events
        timeout_rate: Proportion of events that should timeout
    """
    events = generate_valid_events(count, base_time, timeout_rate)
    with open(file_path, "w", encoding="utf-8") as f:
        for line in events_to_jsonl(events):
            f.write(line + "\n")


def generate_sample_jsonl(base_dir: str) -> str:
    """Generate a sample JSONL file for testing.

    Args:
        base_dir: Directory to create file in

    Returns:
        Path to generated file
    """
    import os
    sample_dir = os.path.join(base_dir, "data")
    os.makedirs(sample_dir, exist_ok=True)
    file_path = os.path.join(sample_dir, "sample_orders.jsonl")
    generate_jsonl_file(file_path, count=50, timeout_rate=0.15)
    return file_path


if __name__ == "__main__":
    # Generate sample data when run directly
    import os
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    file_path = generate_sample_jsonl(base_dir)
    print(f"Generated sample data: {file_path}")