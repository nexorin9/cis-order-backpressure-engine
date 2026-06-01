"""Message queue publisher for review notifications.

Pushes review notification messages to hospital message bus.
"""

import json
import logging
from typing import Optional, Any, Dict
from enum import Enum

logger = logging.getLogger(__name__)


class MQType(str, Enum):
    """Supported message queue types."""
    RABBITMQ = "rabbitmq"
    KAFKA = "kafka"


class MQPublishError(Exception):
    """Raised when publishing to message queue fails."""
    pass


class MQPublisher:
    """Message queue publisher for review notifications.

    Publishes notification messages to hospital message bus
    when orders need review or timeout occurs.
    """

    def __init__(
        self,
        mq_type: str,
        url: str,
        exchange: str = "hospital.notifications",
        routing_key: str = "order.review",
        topic: Optional[str] = None
    ):
        """Initialize MQ publisher.

        Args:
            mq_type: Message queue type ("rabbitmq" or "kafka")
            url: Connection URL
            exchange: Exchange name (RabbitMQ)
            routing_key: Routing key for messages
            topic: Kafka topic alternative
        """
        self.mq_type = MQType(mq_type.lower())
        self.url = url
        self.exchange = exchange
        self.routing_key = routing_key
        self.topic = topic or routing_key
        self._connected = False
        self._publisher: Optional[Any] = None

    def connect(self) -> None:
        """Establish connection to message queue broker.

        Raises:
            MQPublishError: If connection fails
        """
        try:
            if self.mq_type == MQType.RABBITMQ:
                self._connect_rabbitmq()
            elif self.mq_type == MQType.KAFKA:
                self._connect_kafka()
            else:
                raise MQPublishError(f"Unsupported MQ type: {self.mq_type}")
            self._connected = True
            logger.info(
                "MQ publisher connected: %s at %s, exchange/topic: %s",
                self.mq_type.value, self.url, self.exchange or self.topic
            )
        except Exception as e:
            raise MQPublishError(f"Failed to connect to {self.mq_type.value}: {e}") from e

    def _connect_rabbitmq(self) -> None:
        """Connect to RabbitMQ broker for publishing.

        In production with pika:
        import pika
        credentials = pika.PlainCredentials(user, password)
        parameters = pika.ConnectionParameters(host, port, credentials=credentials)
        self._connection = pika.BlockingConnection(parameters)
        self._channel = self._connection.channel()
        self._channel.exchange_declare(exchange=self.exchange, exchange_type='topic', durable=True)
        self._publisher = self._channel
        """
        logger.debug("RabbitMQ publisher connection stub")
        self._publisher = {"type": "rabbitmq", "connected": True}

    def _connect_kafka(self) -> None:
        """Connect to Kafka broker for publishing.

        In production with kafka-python:
        from kafka import KafkaProducer
        self._publisher = KafkaProducer(
            bootstrap_servers=self.url,
            value_serializer=lambda m: json.dumps(m).encode('utf-8')
        )
        """
        logger.debug("Kafka producer connection stub")
        self._publisher = {"type": "kafka", "connected": True}

    def disconnect(self) -> None:
        """Close connection to message queue broker."""
        if self._publisher and hasattr(self._publisher, 'flush'):
            self._publisher.flush()
        self._connected = False
        self._publisher = None
        logger.info("MQ publisher disconnected: %s", self.mq_type.value)

    def is_connected(self) -> bool:
        """Check if publisher is connected to broker.

        Returns:
            True if connected, False otherwise
        """
        return self._connected

    def publish_review_notification(
        self,
        order_id: str,
        dept: str,
        reviewer_id: str,
        timeout_minutes: int,
        escalation_level: int = 1,
        message: Optional[str] = None
    ) -> bool:
        """Publish review notification for an order.

        Args:
            order_id: Order identifier
            dept: Department code
            reviewer_id: Assigned reviewer ID
            timeout_minutes: Timeout threshold in minutes
            escalation_level: Current escalation level (1, 2, or 3)
            message: Optional custom message

        Returns:
            True if published successfully, False otherwise
        """
        if not self._connected:
            raise MQPublishError("Publisher not connected. Call connect() first.")

        notification = {
            "type": "review_notification",
            "order_id": order_id,
            "dept": dept,
            "reviewer_id": reviewer_id,
            "timeout_minutes": timeout_minutes,
            "escalation_level": escalation_level,
            "message": message or f"Order {order_id} requires review attention",
        }

        return self._publish(notification)

    def publish_timeout_alert(
        self,
        order_id: str,
        dept: str,
        reviewer_id: str,
        timeout_minutes: int,
        elapsed_minutes: float,
        escalation_level: int = 1
    ) -> bool:
        """Publish timeout alert for an order.

        Args:
            order_id: Order identifier
            dept: Department code
            reviewer_id: Assigned reviewer ID
            timeout_minutes: Configured timeout threshold
            elapsed_minutes: Actual elapsed time since order creation
            escalation_level: Current escalation level

        Returns:
            True if published successfully, False otherwise
        """
        if not self._connected:
            raise MQPublishError("Publisher not connected. Call connect() first.")

        alert = {
            "type": "timeout_alert",
            "order_id": order_id,
            "dept": dept,
            "reviewer_id": reviewer_id,
            "timeout_minutes": timeout_minutes,
            "elapsed_minutes": elapsed_minutes,
            "escalation_level": escalation_level,
            "message": f"Order {order_id} has exceeded timeout threshold",
        }

        return self._publish(alert)

    def publish_escalation(
        self,
        order_id: str,
        dept: str,
        from_level: int,
        to_level: int,
        reason: str,
        original_reviewer_id: Optional[str] = None
    ) -> bool:
        """Publish escalation notification.

        Args:
            order_id: Order identifier
            dept: Department code
            from_level: Previous escalation level
            to_level: New escalation level
            reason: Reason for escalation
            original_reviewer_id: Original assigned reviewer

        Returns:
            True if published successfully, False otherwise
        """
        if not self._connected:
            raise MQPublishError("Publisher not connected. Call connect() first.")

        escalation = {
            "type": "escalation",
            "order_id": order_id,
            "dept": dept,
            "from_level": from_level,
            "to_level": to_level,
            "reason": reason,
            "original_reviewer_id": original_reviewer_id,
            "message": f"Order {order_id} escalated from L{from_level} to L{to_level}: {reason}",
        }

        return self._publish(escalation)

    def _publish(self, message: Dict[str, Any]) -> bool:
        """Publish a message to the message queue.

        Args:
            message: Message payload as dictionary

        Returns:
            True if successful
        """
        try:
            if self.mq_type == MQType.RABBITMQ:
                return self._publish_rabbitmq(message)
            elif self.mq_type == MQType.KAFKA:
                return self._publish_kafka(message)
        except Exception as e:
            logger.error("Failed to publish message: %s", e)
            return False

        return False

    def _publish_rabbitmq(self, message: Dict[str, Any]) -> bool:
        """Publish message to RabbitMQ.

        In production with pika:
        self._channel.basic_publish(
            exchange=self.exchange,
            routing_key=self.routing_key,
            body=json.dumps(message),
            properties=pika.BasicProperties(delivery_mode=2)  # persistent
        )
        """
        logger.debug(
            "RabbitMQ publish stub: %s -> %s/%s",
            message.get("type"), self.exchange, self.routing_key
        )
        return True

    def _publish_kafka(self, message: Dict[str, Any]) -> bool:
        """Publish message to Kafka.

        In production with kafka-python:
        self._publisher.send(self.topic, value=message)
        """
        logger.debug("Kafka publish stub: %s -> %s", message.get("type"), self.topic)
        return True


def create_mq_publisher(
    mq_type: str,
    url: str,
    exchange: str = "hospital.notifications",
    routing_key: str = "order.review",
    topic: Optional[str] = None
) -> MQPublisher:
    """Factory function to create MQ publisher.

    Args:
        mq_type: Message queue type ("rabbitmq" or "kafka")
        url: Connection URL
        exchange: Exchange name (RabbitMQ)
        routing_key: Routing key for messages
        topic: Kafka topic alternative

    Returns:
        MQPublisher instance
    """
    return MQPublisher(
        mq_type=mq_type,
        url=url,
        exchange=exchange,
        routing_key=routing_key,
        topic=topic
    )