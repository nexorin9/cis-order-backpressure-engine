"""Integration tests for message queue adapters.

Tests MQ adapter, publisher, and fallback functionality.
"""

import pytest
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock

from ingest.models import OrderEvent, ConfirmStatus, PatientRiskLevel
from ingest.his_parser import HISParser
from ingest.mq_adapter import MQConsumer, MQType, create_mq_consumer, MQConnectionError
from ingest.mq_publisher import MQPublisher, create_mq_publisher, MQPublishError
from ingest.mq_fallback import (
    MQFallbackAdapter, AdaptiveMQAdapter, FallbackMode
)


class TestMQConsumer:
    """Tests for MQConsumer."""

    def test_consumer_initialization(self):
        """Test consumer can be initialized with valid params."""
        consumer = MQConsumer(
            mq_type="rabbitmq",
            url="amqp://localhost:5672",
            queue="order_events"
        )
        assert consumer.mq_type == MQType.RABBITMQ
        assert consumer.url == "amqp://localhost:5672"
        assert consumer.queue == "order_events"

    def test_consumer_kafka_initialization(self):
        """Test consumer can be initialized for Kafka."""
        consumer = MQConsumer(
            mq_type="kafka",
            url="localhost:9092",
            queue="order-events",
            consumer_group="order-consumer-group"
        )
        assert consumer.mq_type == MQType.KAFKA
        assert consumer.consumer_group == "order-consumer-group"

    def test_consumer_connect_disconnect(self):
        """Test consumer connect and disconnect."""
        consumer = MQConsumer(
            mq_type="rabbitmq",
            url="amqp://localhost:5672",
            queue="order_events"
        )
        consumer.connect()
        assert consumer.is_connected() is True

        consumer.disconnect()
        assert consumer.is_connected() is False

    def test_consumer_consume_not_connected(self):
        """Test consume raises error when not connected."""
        consumer = MQConsumer(
            mq_type="rabbitmq",
            url="amqp://localhost:5672",
            queue="order_events"
        )
        with pytest.raises(MQConnectionError):
            consumer.consume()

    def test_consumer_consume_empty_stub(self):
        """Test consume returns empty list in stub mode."""
        consumer = MQConsumer(
            mq_type="rabbitmq",
            url="amqp://localhost:5672",
            queue="order_events"
        )
        consumer.connect()
        events = consumer.consume()
        assert events == []

    def test_create_mq_consumer_factory(self):
        """Test factory function creates correct consumer type."""
        consumer = create_mq_consumer(
            mq_type="kafka",
            url="localhost:9092",
            queue="test-topic"
        )
        assert isinstance(consumer, MQConsumer)
        assert consumer.mq_type == MQType.KAFKA


class TestMQPublisher:
    """Tests for MQPublisher."""

    def test_publisher_initialization(self):
        """Test publisher can be initialized."""
        publisher = MQPublisher(
            mq_type="rabbitmq",
            url="amqp://localhost:5672",
            exchange="hospital.notifications"
        )
        assert publisher.mq_type == MQType.RABBITMQ
        assert publisher.exchange == "hospital.notifications"

    def test_publisher_kafka_initialization(self):
        """Test publisher can be initialized for Kafka."""
        publisher = MQPublisher(
            mq_type="kafka",
            url="localhost:9092",
            topic="order.review"
        )
        assert publisher.mq_type == MQType.KAFKA
        assert publisher.topic == "order.review"

    def test_publisher_connect_disconnect(self):
        """Test publisher connect and disconnect."""
        publisher = MQPublisher(
            mq_type="rabbitmq",
            url="amqp://localhost:5672"
        )
        publisher.connect()
        assert publisher.is_connected() is True

        publisher.disconnect()
        assert publisher.is_connected() is False

    def test_publish_review_notification_not_connected(self):
        """Test publish raises error when not connected."""
        publisher = MQPublisher(
            mq_type="rabbitmq",
            url="amqp://localhost:5672"
        )
        with pytest.raises(MQPublishError):
            publisher.publish_review_notification(
                order_id="ORD001",
                dept="CARDIO",
                reviewer_id="PHARM001",
                timeout_minutes=30
            )

    def test_publish_review_notification_success(self):
        """Test successful review notification publish."""
        publisher = MQPublisher(
            mq_type="rabbitmq",
            url="amqp://localhost:5672"
        )
        publisher.connect()
        result = publisher.publish_review_notification(
            order_id="ORD001",
            dept="CARDIO",
            reviewer_id="PHARM001",
            timeout_minutes=30
        )
        assert result is True

    def test_publish_timeout_alert(self):
        """Test timeout alert publishing."""
        publisher = MQPublisher(
            mq_type="rabbitmq",
            url="amqp://localhost:5672"
        )
        publisher.connect()
        result = publisher.publish_timeout_alert(
            order_id="ORD001",
            dept="CARDIO",
            reviewer_id="PHARM001",
            timeout_minutes=30,
            elapsed_minutes=45.5
        )
        assert result is True

    def test_publish_escalation(self):
        """Test escalation notification publishing."""
        publisher = MQPublisher(
            mq_type="rabbitmq",
            url="amqp://localhost:5672"
        )
        publisher.connect()
        result = publisher.publish_escalation(
            order_id="ORD001",
            dept="CARDIO",
            from_level=1,
            to_level=2,
            reason="timeout"
        )
        assert result is True

    def test_create_mq_publisher_factory(self):
        """Test factory function creates correct publisher type."""
        publisher = create_mq_publisher(
            mq_type="kafka",
            url="localhost:9092",
            topic="test-topic"
        )
        assert isinstance(publisher, MQPublisher)
        assert publisher.mq_type == MQType.KAFKA


class TestMQFallbackAdapter:
    """Tests for MQFallbackAdapter."""

    def test_fallback_initialization(self, tmp_path):
        """Test fallback adapter initialization."""
        adapter = MQFallbackAdapter(
            poll_directory=str(tmp_path / "poll"),
            fallback_directory=str(tmp_path / "fallback")
        )
        assert adapter._fallback_mode == FallbackMode.DISABLED
        assert adapter.is_mq_available() is False

    def test_set_mq_available(self, tmp_path):
        """Test setting MQ availability."""
        adapter = MQFallbackAdapter(
            poll_directory=str(tmp_path / "poll"),
            fallback_directory=str(tmp_path / "fallback")
        )
        adapter.set_mq_available(True)
        assert adapter.is_mq_available() is True
        assert adapter.is_fallback_mode() is False

        adapter.set_mq_available(False)
        assert adapter.is_mq_available() is False

    def test_fallback_mode_activation(self, tmp_path):
        """Test fallback mode activates when MQ goes unavailable."""
        adapter = MQFallbackAdapter(
            poll_directory=str(tmp_path / "poll"),
            fallback_directory=str(tmp_path / "fallback")
        )
        # Simulate MQ going unavailable from initial state
        adapter.set_mq_available(False)
        assert adapter.is_fallback_mode() is True
        assert adapter.get_fallback_mode() == FallbackMode.FILE_POLLING

    def test_poll_empty_directory(self, tmp_path):
        """Test polling an empty directory."""
        adapter = MQFallbackAdapter(
            poll_directory=str(tmp_path / "poll"),
            fallback_directory=str(tmp_path / "fallback")
        )
        adapter.set_mq_available(False)
        events = adapter.poll_once()
        assert events == []

    def test_poll_directory_with_file(self, tmp_path):
        """Test polling a directory with JSONL file."""
        # Create poll directory
        poll_dir = tmp_path / "poll"
        poll_dir.mkdir()

        # Create test file
        test_file = poll_dir / "test.jsonl"
        test_file.write_text(
            '{"order_id":"ORD001","timestamp":"2026-06-01T10:00:00","rule_result":"hit",'
            '"reviewer_id":"PHARM001","confirm_status":"pending","dept":"CARDIO",'
            '"patient_risk_level":"high"}\n'
        )
        # Make file older than 60 seconds to pass the age check
        import os
        import time
        old_time = time.time() - 120
        os.utime(test_file, (old_time, old_time))

        adapter = MQFallbackAdapter(
            poll_directory=str(poll_dir),
            fallback_directory=str(tmp_path / "fallback")
        )
        adapter.set_mq_available(False)
        events = adapter.poll_once()
        assert len(events) == 1
        assert events[0].order_id == "ORD001"

    def test_recovery_callback(self, tmp_path):
        """Test callback registration for MQ recovery."""
        adapter = MQFallbackAdapter(
            poll_directory=str(tmp_path / "poll"),
            fallback_directory=str(tmp_path / "fallback")
        )

        callback_called = []
        def recovery_callback():
            callback_called.append(True)

        adapter.on_mq_recovery(recovery_callback)
        # Callback is registered but not yet triggered
        # In stub mode, recovery triggers only when transitioning from unavailable to available
        # when there was a previous unavailable state
        assert len(callback_called) == 0

    def test_reset_processed_files(self, tmp_path):
        """Test resetting processed files list."""
        adapter = MQFallbackAdapter(
            poll_directory=str(tmp_path / "poll"),
            fallback_directory=str(tmp_path / "fallback")
        )
        adapter._processed_files.add("/some/file.jsonl")
        assert len(adapter._processed_files) == 1

        adapter.reset_processed_files()
        assert len(adapter._processed_files) == 0


class TestAdaptiveMQAdapter:
    """Tests for AdaptiveMQAdapter."""

    def test_adaptive_initialization(self, tmp_path):
        """Test adaptive adapter initialization."""
        consumer = MQConsumer(
            mq_type="rabbitmq",
            url="amqp://localhost:5672",
            queue="order_events"
        )
        fallback = MQFallbackAdapter(
            poll_directory=str(tmp_path / "poll"),
            fallback_directory=str(tmp_path / "fallback")
        )

        adapter = AdaptiveMQAdapter(consumer, fallback)
        assert adapter.mq_consumer is consumer
        assert adapter.fallback_adapter is fallback

    def test_adaptive_connect_success(self, tmp_path):
        """Test adaptive connect with successful MQ connection."""
        consumer = MQConsumer(
            mq_type="rabbitmq",
            url="amqp://localhost:5672",
            queue="order_events"
        )
        fallback = MQFallbackAdapter(
            poll_directory=str(tmp_path / "poll"),
            fallback_directory=str(tmp_path / "fallback")
        )

        adapter = AdaptiveMQAdapter(consumer, fallback)
        adapter.connect()
        assert adapter.is_connected() is True

    def test_adaptive_disconnect(self, tmp_path):
        """Test adaptive disconnect."""
        consumer = MQConsumer(
            mq_type="rabbitmq",
            url="amqp://localhost:5672",
            queue="order_events"
        )
        fallback = MQFallbackAdapter(
            poll_directory=str(tmp_path / "poll"),
            fallback_directory=str(tmp_path / "fallback")
        )

        adapter = AdaptiveMQAdapter(consumer, fallback)
        adapter.connect()
        adapter.disconnect()
        assert adapter.is_connected() is False

    def test_adaptive_fetch_fallback(self, tmp_path):
        """Test fetch falls back to file polling when MQ unavailable."""
        consumer = MQConsumer(
            mq_type="rabbitmq",
            url="amqp://localhost:5672",
            queue="order_events"
        )
        fallback = MQFallbackAdapter(
            poll_directory=str(tmp_path / "poll"),
            fallback_directory=str(tmp_path / "fallback")
        )

        adapter = AdaptiveMQAdapter(consumer, fallback)
        # Without connecting, it should use fallback
        fallback.set_mq_available(False)
        events = adapter.fetch_events()
        assert events == []