"""Message queue consumer adapter for HIS order events.

Supports RabbitMQ and Kafka with automatic type detection.
"""

import json
import logging
from typing import Optional, Callable, Any
from enum import Enum

from .models import OrderEvent
from .his_parser import HISParser

logger = logging.getLogger(__name__)


class MQType(str, Enum):
    """Supported message queue types."""
    RABBITMQ = "rabbitmq"
    KAFKA = "kafka"


class MQConnectionError(Exception):
    """Raised when connection to message queue fails."""
    pass


class MQConsumer:
    """Message queue consumer for HIS order events.

    Supports RabbitMQ and Kafka with configuration-based switching.
    """

    def __init__(
        self,
        mq_type: str,
        url: str,
        queue: str,
        topic: Optional[str] = None,
        consumer_group: Optional[str] = None,
        parser: Optional[HISParser] = None
    ):
        """Initialize MQ consumer.

        Args:
            mq_type: Message queue type ("rabbitmq" or "kafka")
            url: Connection URL
            queue: Queue name (RabbitMQ) or topic (Kafka)
            topic: Kafka topic (alternative specification)
            consumer_group: Consumer group ID for Kafka
            parser: HISParser instance for parsing events
        """
        self.mq_type = MQType(mq_type.lower())
        self.url = url
        self.queue = queue
        self.topic = topic
        self.consumer_group = consumer_group
        self.parser = parser or HISParser(lenient=True)
        self._connected = False
        self._consumer: Optional[Any] = None

    def connect(self) -> None:
        """Establish connection to message queue broker.

        Raises:
            MQConnectionError: If connection fails
        """
        try:
            if self.mq_type == MQType.RABBITMQ:
                self._connect_rabbitmq()
            elif self.mq_type == MQType.KAFKA:
                self._connect_kafka()
            else:
                raise MQConnectionError(f"Unsupported MQ type: {self.mq_type}")
            self._connected = True
            logger.info(
                "MQ consumer connected: %s at %s, queue/topic: %s",
                self.mq_type.value, self.url, self.queue or self.topic
            )
        except Exception as e:
            raise MQConnectionError(f"Failed to connect to {self.mq_type.value}: {e}") from e

    def _connect_rabbitmq(self) -> None:
        """Connect to RabbitMQ broker.

        In production, this would use pika library:
        import pika
        credentials = pika.PlainCredentials(user, password)
        parameters = pika.ConnectionParameters(host, port, credentials=credentials)
        self._connection = pika.BlockingConnection(parameters)
        self._channel = self._connection.channel()
        self._channel.queue_declare(queue=self.queue, durable=True)
        self._consumer = self._channel
        """
        # Stub implementation for development/testing
        logger.debug("RabbitMQ connection stub (production would use pika)")
        self._consumer = {"type": "rabbitmq", "connected": True}

    def _connect_kafka(self) -> None:
        """Connect to Kafka broker.

        In production, this would use kafka-python library:
        from kafka import KafkaConsumer
        self._consumer = KafkaConsumer(
            self.topic or self.queue,
            bootstrap_servers=self.url,
            group_id=self.consumer_group,
            value_deserializer=lambda m: json.loads(m.decode('utf-8')),
            auto_offset_reset='earliest'
        )
        """
        # Stub implementation for development/testing
        logger.debug("Kafka connection stub (production would use kafka-python)")
        self._consumer = {"type": "kafka", "connected": True}

    def disconnect(self) -> None:
        """Close connection to message queue broker."""
        if self._consumer and hasattr(self._consumer, 'close'):
            self._consumer.close()
        self._connected = False
        self._consumer = None
        logger.info("MQ consumer disconnected: %s", self.mq_type.value)

    def is_connected(self) -> bool:
        """Check if consumer is connected to broker.

        Returns:
            True if connected, False otherwise
        """
        return self._connected

    def consume(self, max_messages: Optional[int] = None) -> list[OrderEvent]:
        """Consume order events from message queue.

        Args:
            max_messages: Maximum number of messages to consume (None for unlimited)

        Returns:
            List of OrderEvent objects
        """
        if not self._connected:
            raise MQConnectionError("Consumer not connected. Call connect() first.")

        events = []
        count = 0

        try:
            if self.mq_type == MQType.RABBITMQ:
                events = self._consume_rabbitmq(max_messages)
            elif self.mq_type == MQType.KAFKA:
                events = self._consume_kafka(max_messages)
        except Exception as e:
            logger.error("Error consuming from %s: %s", self.mq_type.value, e)
            raise MQConnectionError(f"Consume failed: {e}") from e

        logger.info("Consumed %d events from %s", len(events), self.mq_type.value)
        return events

    def _consume_rabbitmq(self, max_messages: Optional[int]) -> list[OrderEvent]:
        """Consume messages from RabbitMQ.

        In production with pika:
        def callback(ch, method, properties, body):
            event = self.parser.parse_line(body.decode('utf-8'), 0)
            events.append(event)
            if max_messages and len(events) >= max_messages:
                self._channel.stop_consuming()

        self._channel.basic_consume(queue=self.queue, on_message_callback=callback)
        self._channel.start_consuming()
        """
        # Stub: return empty list, production would use pika
        logger.debug("RabbitMQ consume stub (production would use pika)")
        return []

    def _consume_kafka(self, max_messages: Optional[int]) -> list[OrderEvent]:
        """Consume messages from Kafka.

        In production with kafka-python:
        for message in self._consumer:
            event_data = message.value
            event = OrderEvent(**event_data)
            events.append(event)
            if max_messages and len(events) >= max_messages:
                break
        """
        # Stub: return empty list, production would use kafka-python
        logger.debug("Kafka consume stub (production would use kafka-python)")
        return []

    def commit(self) -> None:
        """Commit consumed messages offset."""
        if self._consumer and hasattr(self._consumer, 'commit'):
            self._consumer.commit()
        logger.debug("MQ consumer offset committed")


def create_mq_consumer(
    mq_type: str,
    url: str,
    queue: str,
    topic: Optional[str] = None,
    consumer_group: Optional[str] = None
) -> MQConsumer:
    """Factory function to create MQ consumer.

    Args:
        mq_type: Message queue type ("rabbitmq" or "kafka")
        url: Connection URL
        queue: Queue name (RabbitMQ) or topic (Kafka)
        topic: Kafka topic alternative
        consumer_group: Consumer group ID for Kafka

    Returns:
        MQConsumer instance
    """
    return MQConsumer(
        mq_type=mq_type,
        url=url,
        queue=queue,
        topic=topic,
        consumer_group=consumer_group
    )