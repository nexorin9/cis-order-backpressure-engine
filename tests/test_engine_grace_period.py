"""Unit tests for engine/grace_period.py and engine/grace_handler.py."""
import pytest
from datetime import datetime, timedelta

import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from engine.grace_period import GracePeriodConfig, DEFAULT_GRACE_PERIOD
from engine.grace_handler import GraceHandler


class TestGracePeriodConfig:
    """Test GracePeriodConfig configuration class."""

    def test_default_enabled(self):
        assert DEFAULT_GRACE_PERIOD.enabled is True
        assert DEFAULT_GRACE_PERIOD.max_delay_minutes == 30

    def test_get_max_delay_minutes_from_minutes(self):
        config = GracePeriodConfig(enabled=True, max_delay_minutes=45)
        assert config.get_max_delay_minutes() == 45

    def test_get_max_delay_minutes_from_hours(self):
        config = GracePeriodConfig(enabled=True, max_delay_hours=2)
        assert config.get_max_delay_minutes() == 120

    def test_get_max_delay_minutes_prefers_hours(self):
        config = GracePeriodConfig(enabled=True, max_delay_minutes=30, max_delay_hours=1)
        assert config.get_max_delay_minutes() == 60  # hours takes precedence

    def test_is_within_grace_enabled_true(self):
        config = GracePeriodConfig(enabled=True, max_delay_minutes=30)
        assert config.is_within_grace(20) is True
        assert config.is_within_grace(30) is True
        assert config.is_within_grace(31) is False

    def test_is_within_grace_disabled(self):
        config = GracePeriodConfig(enabled=False, max_delay_minutes=30)
        assert config.is_within_grace(10) is False
        assert config.is_within_grace(5) is False

    def test_to_dict(self):
        config = GracePeriodConfig(enabled=True, max_delay_minutes=45)
        d = config.to_dict()
        assert d["enabled"] is True
        assert d["max_delay_minutes"] == 45

    def test_from_dict(self):
        data = {"enabled": True, "max_delay_minutes": 60}
        config = GracePeriodConfig.from_dict(data)
        assert config.enabled is True
        assert config.max_delay_minutes == 60


class TestGraceHandler:
    """Test GraceHandler processing class."""

    def test_check_grace_within_grace(self):
        handler = GraceHandler(config=DEFAULT_GRACE_PERIOD)
        deadline = datetime(2026, 6, 1, 10, 0, 0)
        sign_time = datetime(2026, 6, 1, 10, 20, 0)  # 20 min late

        result = handler.check_grace_and_handle(
            original_deadline=deadline,
            actual_sign_time=sign_time,
            order_id="ORDER001",
            actor="药师张三",
        )

        assert result["event_type"] == "grace_confirmed"
        assert result["is_grace"] is True
        assert result["delay_minutes"] == 20

    def test_check_grace_exceeded_grace(self):
        handler = GraceHandler(config=DEFAULT_GRACE_PERIOD)
        deadline = datetime(2026, 6, 1, 10, 0, 0)
        sign_time = datetime(2026, 6, 1, 10, 45, 0)  # 45 min late

        result = handler.check_grace_and_handle(
            original_deadline=deadline,
            actual_sign_time=sign_time,
            order_id="ORDER001",
            actor="药师张三",
        )

        assert result["event_type"] == "timeout"
        assert result["is_grace"] is False
        assert result["delay_minutes"] == 45

    def test_check_grace_exactly_at_limit(self):
        handler = GraceHandler(config=DEFAULT_GRACE_PERIOD)
        deadline = datetime(2026, 6, 1, 10, 0, 0)
        sign_time = datetime(2026, 6, 1, 10, 30, 0)  # exactly 30 min

        result = handler.check_grace_and_handle(
            original_deadline=deadline,
            actual_sign_time=sign_time,
            order_id="ORDER001",
            actor="药师张三",
        )

        assert result["event_type"] == "grace_confirmed"
        assert result["is_grace"] is True

    def test_check_grace_with_reason_and_approver(self):
        handler = GraceHandler(config=DEFAULT_GRACE_PERIOD)
        deadline = datetime(2026, 6, 1, 10, 0, 0)
        sign_time = datetime(2026, 6, 1, 10, 15, 0)

        result = handler.check_grace_and_handle(
            original_deadline=deadline,
            actual_sign_time=sign_time,
            order_id="ORDER001",
            actor="药师张三",
            reason="医师口头授权",
            approver="主任李四",
        )

        assert result["reason"] == "医师口头授权"
        assert result["approver"] == "主任李四"

    def test_audit_callback(self):
        callback_results = []
        def callback(entry):
            callback_results.append(entry)

        handler = GraceHandler(config=DEFAULT_GRACE_PERIOD, audit_callback=callback)
        deadline = datetime(2026, 6, 1, 10, 0, 0)
        sign_time = datetime(2026, 6, 1, 10, 15, 0)

        handler.check_grace_and_handle(
            original_deadline=deadline,
            actual_sign_time=sign_time,
            order_id="ORDER001",
            actor="药师张三",
        )

        assert len(callback_results) == 1
        assert callback_results[0]["event_type"] == "grace_confirmed"

    def test_resolve_conflict_grace_precedence(self):
        handler = GraceHandler()
        config = GracePeriodConfig(grace_takes_precedence=True)

        result = handler.resolve_conflict(has_timeout=True, has_grace=True, grace_config=config)
        assert result == "grace_confirmed"

    def test_resolve_conflict_timeout_precedence(self):
        handler = GraceHandler()
        config = GracePeriodConfig(grace_takes_precedence=False)

        result = handler.resolve_conflict(has_timeout=True, has_grace=True, grace_config=config)
        assert result == "timeout"

    def test_resolve_conflict_only_timeout(self):
        handler = GraceHandler()
        result = handler.resolve_conflict(has_timeout=True, has_grace=False)
        assert result == "timeout"

    def test_resolve_conflict_only_grace(self):
        handler = GraceHandler()
        result = handler.resolve_conflict(has_timeout=False, has_grace=True)
        assert result == "grace_confirmed"

    def test_get_grace_status_within_grace(self):
        handler = GraceHandler()
        status = handler.get_grace_status(delay_minutes=20)
        assert status["is_within_grace"] is True
        assert status["excess_minutes"] == 0

    def test_get_grace_status_exceeded(self):
        handler = GraceHandler()
        status = handler.get_grace_status(delay_minutes=50)
        assert status["is_within_grace"] is False
        assert status["excess_minutes"] == 20
