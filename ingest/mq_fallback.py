"""Fallback adapter for file polling when message queue is unavailable.

Provides graceful degradation from MQ consumption to file-based polling.
"""

import os
import time
import logging
from typing import Optional, List, Callable
from pathlib import Path

from .models import OrderEvent
from .his_parser import HISParser, HISParserError, parse_file

logger = logging.getLogger(__name__)


class FallbackMode(str):
    """Fallback mode enumeration."""
    FILE_POLLING = "file_polling"
    REST_HOOK = "rest_hook"
    DISABLED = "disabled"


class MQFallbackAdapter:
    """Fallback adapter that switches to file polling when MQ is unavailable.

    Monitors MQ connectivity and automatically degrades to polling
    a configured directory for JSONL files when the broker is down.
    """

    def __init__(
        self,
        poll_directory: str,
        fallback_directory: str,
        poll_interval: int = 60,
        mq_check_interval: int = 300,
        pattern: str = "*.jsonl",
        parser: Optional[HISParser] = None
    ):
        """Initialize fallback adapter.

        Args:
            poll_directory: Primary directory to poll when MQ is unavailable
            fallback_directory: Fallback directory for additional files
            poll_interval: Seconds between directory polls
            mq_check_interval: Seconds between MQ connectivity checks
            pattern: Glob pattern for matching JSONL files
            parser: HISParser instance for parsing events
        """
        self.poll_directory = Path(poll_directory)
        self.fallback_directory = Path(fallback_directory)
        self.poll_interval = poll_interval
        self.mq_check_interval = mq_check_interval
        self.pattern = pattern
        self.parser = parser or HISParser(lenient=True)

        self._mq_available = False
        self._fallback_mode = FallbackMode.DISABLED
        self._last_mq_check = 0
        self._last_poll = 0
        self._processed_files: set[str] = set()
        self._mq_recovery_callbacks: List[Callable[[], None]] = []

    def set_mq_available(self, available: bool) -> None:
        """Set message queue availability status.

        Args:
            available: True if MQ is available, False otherwise
        """
        was_unavailable = not self._mq_available
        self._mq_available = available

        if available and was_unavailable:
            # MQ recovered - notify callbacks
            self._fallback_mode = FallbackMode.DISABLED
            logger.info("MQ connection recovered, exiting fallback mode")
            for callback in self._mq_recovery_callbacks:
                try:
                    callback()
                except Exception as e:
                    logger.error("Error in MQ recovery callback: %s", e)
        elif not available and was_unavailable:
            self._fallback_mode = FallbackMode.FILE_POLLING
            logger.warning("MQ unavailable, entering fallback file polling mode")

    def is_mq_available(self) -> bool:
        """Check if message queue is currently available.

        Returns:
            True if MQ is available, False otherwise
        """
        return self._mq_available

    def is_fallback_mode(self) -> bool:
        """Check if currently in fallback mode.

        Returns:
            True if in fallback (file polling) mode
        """
        return self._fallback_mode == FallbackMode.FILE_POLLING

    def get_fallback_mode(self) -> FallbackMode:
        """Get current fallback mode.

        Returns:
            Current FallbackMode value
        """
        return self._fallback_mode

    def poll_once(self) -> List[OrderEvent]:
        """Poll directories for new order events once.

        Returns:
            List of OrderEvent objects found in new files
        """
        events = []

        for directory in [self.poll_directory, self.fallback_directory]:
            if not directory.exists():
                continue

            try:
                new_events = self._poll_directory(directory)
                events.extend(new_events)
            except Exception as e:
                logger.error("Error polling directory %s: %s", directory, e)

        return events

    def _poll_directory(self, directory: Path) -> List[OrderEvent]:
        """Poll a specific directory for new JSONL files.

        Args:
            directory: Directory path to poll

        Returns:
            List of OrderEvent objects from new files
        """
        events = []

        for file_path in directory.glob(self.pattern):
            if str(file_path) in self._processed_files:
                continue

            # Skip files that are still being written (小于60秒)
            file_age = time.time() - os.path.getmtime(file_path)
            if file_age < 60:
                logger.debug("Skipping recently modified file: %s", file_path)
                continue

            try:
                file_events = parse_file(str(file_path), lenient=True)
                if file_events:
                    events.extend(file_events)
                    self._processed_files.add(str(file_path))
                    logger.info(
                        "Polled %d events from %s (fallback mode)",
                        len(file_events), file_path.name
                    )
            except HISParserError as e:
                logger.error("Error parsing file %s: %s", file_path, e)

        return events

    def check_mq_and_switch(self) -> bool:
        """Check MQ availability and switch modes if needed.

        This should be called periodically by a scheduler.

        Returns:
            True if MQ is available, False if in fallback mode
        """
        current_time = time.time()

        # Throttle MQ checks
        if current_time - self._last_mq_check < self.mq_check_interval:
            return self._mq_available
        self._last_mq_check = current_time

        # In fallback mode, check if MQ is available again
        if not self._mq_available:
            # In production, this would attempt a real MQ connection
            # For now, we simulate the check
            logger.debug("MQ availability check: simulated (stub)")
            # Simulate recovery for testing
            # In production: try to connect, if success -> set_mq_available(True)
            pass

        return self._mq_available

    def start_fallback_poll(self, duration_seconds: Optional[int] = None) -> None:
        """Start continuous fallback polling.

        Args:
            duration_seconds: How long to poll (None for indefinite)
        """
        start_time = time.time()

        logger.info(
            "Starting fallback polling: dir=%s, interval=%ds",
            self.poll_directory, self.poll_interval
        )

        while self.is_fallback_mode():
            if duration_seconds and (time.time() - start_time) >= duration_seconds:
                break

            self.poll_once()
            time.sleep(self.poll_interval)

            # Check if MQ recovered
            if self.check_mq_and_switch():
                break

        logger.info("Fallback polling stopped")

    def on_mq_recovery(self, callback: Callable[[], None]) -> None:
        """Register a callback to be called when MQ recovers.

        Args:
            callback: Function to call on MQ recovery
        """
        self._mq_recovery_callbacks.append(callback)

    def get_processed_files(self) -> List[str]:
        """Get list of already processed files.

        Returns:
            List of file paths that have been processed
        """
        return list(self._processed_files)

    def reset_processed_files(self) -> None:
        """Reset the set of processed files.

        Useful for reprocessing files after a system restart.
        """
        self._processed_files.clear()
        logger.info("Processed files list reset")


class AdaptiveMQAdapter:
    """Adaptive adapter that wraps MQ consumer with automatic fallback.

    Automatically switches between MQ consumption and file polling
    based on MQ availability.
    """

    def __init__(
        self,
        mq_consumer,
        fallback_adapter: MQFallbackAdapter,
        mq_check_interval: int = 60
    ):
        """Initialize adaptive MQ adapter.

        Args:
            mq_consumer: MQConsumer instance to wrap
            fallback_adapter: MQFallbackAdapter for fallback mode
            mq_check_interval: Seconds between MQ availability checks
        """
        self.mq_consumer = mq_consumer
        self.fallback_adapter = fallback_adapter
        self.mq_check_interval = mq_check_interval
        self._last_mq_check = 0

    def connect(self) -> None:
        """Connect to message queue with fallback readiness."""
        try:
            self.mq_consumer.connect()
            self.fallback_adapter.set_mq_available(True)
        except Exception as e:
            logger.warning("MQ connection failed, will use fallback: %s", e)
            self.fallback_adapter.set_mq_available(False)

    def disconnect(self) -> None:
        """Disconnect from message queue."""
        self.mq_consumer.disconnect()
        self.fallback_adapter.set_mq_available(False)

    def is_connected(self) -> bool:
        """Check if MQ is connected.

        Returns:
            True if connected to MQ, False otherwise
        """
        return self.mq_consumer.is_connected()

    def fetch_events(self, limit: Optional[int] = None) -> List[OrderEvent]:
        """Fetch events from available source.

        Prioritizes MQ consumption, falls back to file polling
        when MQ is unavailable.

        Args:
            limit: Maximum number of events to fetch

        Returns:
            List of OrderEvent objects
        """
        current_time = time.time()

        # Check MQ availability periodically
        if current_time - self._last_mq_check >= self.mq_check_interval:
            self._last_mq_check = current_time
            try:
                # In production, this would be a real connectivity check
                self.mq_consumer.is_connected()
                self.fallback_adapter.set_mq_available(True)
            except Exception:
                self.fallback_adapter.set_mq_available(False)

        # Try MQ first
        if self.fallback_adapter.is_mq_available():
            try:
                events = self.mq_consumer.consume(max_messages=limit)
                if events:
                    return events
            except Exception as e:
                logger.warning("MQ consume failed, switching to fallback: %s", e)
                self.fallback_adapter.set_mq_available(False)

        # Fall back to file polling
        if self.fallback_adapter.is_fallback_mode():
            return self.fallback_adapter.poll_once()

        return []