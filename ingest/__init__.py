"""HIS order event ingestion module.

Provides parsers, adapters, and synthetic data generators for HIS order events.
"""

from .models import (
    OrderEvent,
    ConfirmStatus,
    ReviewerStatus,
    PatientRiskLevel,
)
from .his_parser import (
    HISParser,
    HISParserError,
    MissingFieldError,
    InvalidFieldError,
    InvalidEnumError,
    parse_line,
    parse_file,
    parse_stream,
)
from .adapter import (
    IngestionAdapter,
    RESTHookAdapter,
    FilePollingAdapter,
    MessageQueueAdapter,
    create_adapter,
)
from .synthetic_data import (
    generate_order_event,
    generate_valid_events,
    generate_edge_case_events,
    generate_jsonl_file,
    generate_sample_jsonl,
    events_to_jsonl,
)
from .mq_adapter import (
    MQConsumer,
    MQType,
    MQConnectionError,
    create_mq_consumer,
)
from .mq_publisher import (
    MQPublisher,
    MQPublishError,
    create_mq_publisher,
)
from .mq_fallback import (
    MQFallbackAdapter,
    AdaptiveMQAdapter,
    FallbackMode,
)

__all__ = [
    # Models
    "OrderEvent",
    "ConfirmStatus",
    "ReviewerStatus",
    "PatientRiskLevel",
    # Parser
    "HISParser",
    "HISParserError",
    "MissingFieldError",
    "InvalidFieldError",
    "InvalidEnumError",
    "parse_line",
    "parse_file",
    "parse_stream",
    # Adapters
    "IngestionAdapter",
    "RESTHookAdapter",
    "FilePollingAdapter",
    "MessageQueueAdapter",
    "create_adapter",
    # MQ Consumer
    "MQConsumer",
    "MQType",
    "MQConnectionError",
    "create_mq_consumer",
    # MQ Publisher
    "MQPublisher",
    "MQPublishError",
    "create_mq_publisher",
    # MQ Fallback
    "MQFallbackAdapter",
    "AdaptiveMQAdapter",
    "FallbackMode",
    # Synthetic data
    "generate_order_event",
    "generate_valid_events",
    "generate_edge_case_events",
    "generate_jsonl_file",
    "generate_sample_jsonl",
    "events_to_jsonl",
]