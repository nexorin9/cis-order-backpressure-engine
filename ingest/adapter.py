"""Adapter interfaces for HIS order event ingestion.

Supports multiple ingestion modes:
- REST Hook: Receive events via HTTP POST
- File Polling: Monitor a directory for new JSONL files
- Message Queue: Consume events from RabbitMQ/Kafka
"""

import abc
import logging
from typing import Iterator, List, Optional

from .models import OrderEvent

logger = logging.getLogger(__name__)


class IngestionAdapter(abc.ABC):
    """Abstract base class for order event ingestion adapters."""

    @abc.abstractmethod
    def connect(self) -> None:
        """Establish connection to the event source."""
        raise NotImplementedError

    @abc.abstractmethod
    def disconnect(self) -> None:
        """Close connection to the event source."""
        raise NotImplementedError

    @abc.abstractmethod
    def fetch_events(self, limit: Optional[int] = None) -> List[OrderEvent]:
        """Fetch new order events.

        Args:
            limit: Maximum number of events to fetch (None for unlimited)

        Returns:
            List of OrderEvent objects
        """
        raise NotImplementedError

    @abc.abstractmethod
    def is_connected(self) -> bool:
        """Check if adapter is connected to the event source.

        Returns:
            True if connected, False otherwise
        """
        raise NotImplementedError


class RESTHookAdapter(IngestionAdapter):
    """REST Hook adapter for receiving HIS order events via HTTP POST.

    Events are pushed to a configured endpoint and must be acknowledged.
    """

    def __init__(
        self,
        endpoint: str,
        api_key: Optional[str] = None,
        timeout: int = 30
    ):
        """Initialize REST Hook adapter.

        Args:
            endpoint: URL to POST events to
            api_key: API key for authentication (optional)
            timeout: Request timeout in seconds
        """
        self.endpoint = endpoint
        self.api_key = api_key
        self.timeout = timeout
        self._connected = False

    def connect(self) -> None:
        """Set up REST hook endpoint."""
        # In production, this would validate the endpoint and set up webhook
        self._connected = True
        logger.info("REST Hook adapter connected to %s", self.endpoint)

    def disconnect(self) -> None:
        """Disconnect REST hook."""
        self._connected = False
        logger.info("REST Hook adapter disconnected")

    def is_connected(self) -> bool:
        """Check if adapter is connected."""
        return self._connected

    def fetch_events(self, limit: Optional[int] = None) -> List[OrderEvent]:
        """Fetch events - not applicable for push-based REST Hook."""
        # REST Hook is push-based, so fetch returns empty list
        # Events are received via the configured webhook endpoint
        logger.debug("REST Hook adapter: fetch_events called (push-based, returns empty)")
        return []


class FilePollingAdapter(IngestionAdapter):
    """File polling adapter for monitoring directories for new JSONL files.

    Polls a configured directory at regular intervals for new files.
    """

    def __init__(
        self,
        directory: str,
        pattern: str = "*.jsonl",
        poll_interval: int = 60
    ):
        """Initialize file polling adapter.

        Args:
            directory: Directory path to monitor
            pattern: Glob pattern for matching files
            poll_interval: Interval in seconds between polls
        """
        self.directory = directory
        self.pattern = pattern
        self.poll_interval = poll_interval
        self._connected = True  # File system always available

    def connect(self) -> None:
        """Validate directory exists and is accessible."""
        import os
        if not os.path.isdir(self.directory):
            raise FileNotFoundError(f"Directory not found: {self.directory}")
        self._connected = True
        logger.info("File polling adapter initialized for %s", self.directory)

    def disconnect(self) -> None:
        """Disconnect file polling - nothing to do."""
        self._connected = False
        logger.info("File polling adapter disconnected")

    def is_connected(self) -> bool:
        """Check if adapter is connected."""
        return self._connected

    def fetch_events(self, limit: Optional[int] = None) -> List[OrderEvent]:
        """Fetch events - delegates to file polling mechanism."""
        # This would be called by a scheduler in production
        # Returns empty list here as this is just the interface
        logger.debug(
            "File polling adapter: fetch_events called (poll-based, implement scheduler)"
        )
        return []


class MessageQueueAdapter(IngestionAdapter):
    """Message queue adapter for consuming events from RabbitMQ/Kafka.

    Subscribes to configured queue/topic and consumes order events.
    """

    def __init__(
        self,
        mq_type: str,  # "rabbitmq" or "kafka"
        url: str,
        queue: str,
        topic: Optional[str] = None,
        consumer_group: Optional[str] = None
    ):
        """Initialize message queue adapter.

        Args:
            mq_type: Message queue type ("rabbitmq" or "kafka")
            url: Connection URL
            queue: Queue or topic name
            topic: Kafka topic (alternative to queue)
            consumer_group: Consumer group ID for Kafka
        """
        self.mq_type = mq_type
        self.url = url
        self.queue = queue
        self.topic = topic
        self.consumer_group = consumer_group
        self._connected = False

    def connect(self) -> None:
        """Connect to message queue broker."""
        # In production, this would establish connection to RabbitMQ/Kafka
        self._connected = True
        logger.info(
            "%s adapter connected to %s, queue/topic: %s",
            self.mq_type, self.url, self.queue or self.topic
        )

    def disconnect(self) -> None:
        """Disconnect from message queue broker."""
        self._connected = False
        logger.info("%s adapter disconnected", self.mq_type)

    def is_connected(self) -> bool:
        """Check if adapter is connected."""
        return self._connected

    def fetch_events(self, limit: Optional[int] = None) -> List[OrderEvent]:
        """Fetch events from message queue."""
        # In production, this would consume from the queue
        logger.debug(
            "%s adapter: fetch_events called (consume-based)",
            self.mq_type
        )
        return []


def create_adapter(
    adapter_type: str,
    **kwargs
) -> IngestionAdapter:
    """Factory function to create an ingestion adapter.

    Args:
        adapter_type: Type of adapter ("rest_hook", "file_polling", "message_queue")
        **kwargs: Adapter-specific configuration

    Returns:
        IngestionAdapter instance

    Raises:
        ValueError: If adapter_type is unknown
    """
    adapters = {
        "rest_hook": RESTHookAdapter,
        "file_polling": FilePollingAdapter,
        "message_queue": MessageQueueAdapter,
    }

    if adapter_type not in adapters:
        raise ValueError(
            f"Unknown adapter type: {adapter_type}. "
            f"Supported types: {list(adapters.keys())}"
        )

    return adapters[adapter_type](**kwargs)