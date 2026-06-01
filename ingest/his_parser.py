"""HIS order log JSONL parser with field validation and error handling."""

import json
import logging
from datetime import datetime
from typing import Iterator, List, Optional

from .models import OrderEvent, ConfirmStatus, ReviewerStatus, PatientRiskLevel

logger = logging.getLogger(__name__)


class HISParserError(Exception):
    """Base exception for HIS parser errors."""
    pass


class MissingFieldError(HISParserError):
    """Raised when a required field is missing."""
    def __init__(self, field: str, line_number: int):
        self.field = field
        self.line_number = line_number
        super().__init__(f"Missing required field '{field}' at line {line_number}")


class InvalidFieldError(HISParserError):
    """Raised when a field has invalid format or value."""
    def __init__(self, field: str, value: str, reason: str, line_number: int):
        self.field = field
        self.value = value
        self.reason = reason
        self.line_number = line_number
        super().__init__(
            f"Invalid field '{field}' at line {line_number}: value '{value}' {reason}"
        )


class InvalidEnumError(InvalidFieldError):
    """Raised when a field value is not in allowed enum values."""
    def __init__(self, field: str, value: str, allowed: str, line_number: int):
        self.allowed = allowed
        super().__init__(field, value, f"must be one of {allowed}", line_number)


def parse_timestamp(value: str) -> datetime:
    """Parse timestamp string to datetime object.

    Args:
        value: ISO format timestamp string

    Returns:
        datetime object

    Raises:
        InvalidFieldError: If timestamp format is invalid
    """
    try:
        # Normalize Z suffix to +00:00 for fromisoformat
        normalized = value.replace("Z", "+00:00")
        # Support both with and without microseconds
        if "." in normalized:
            return datetime.fromisoformat(normalized)
        else:
            return datetime.fromisoformat(normalized)
    except ValueError as e:
        raise InvalidFieldError("timestamp", value, str(e), 0) from e


def validate_enum_field(
    value: str,
    field_name: str,
    enum_class,
    line_number: int
) -> str:
    """Validate that a field value is a valid enum value.

    Args:
        value: The value to validate
        field_name: Name of the field (for error messages)
        enum_class: The enum class to validate against
        line_number: Line number (for error messages)

    Returns:
        The normalized lowercase value

    Raises:
        InvalidEnumError: If value is not a valid enum value
    """
    try:
        enum_value = enum_class(value.lower())
        return value.lower()
    except ValueError:
        allowed = [e.value for e in enum_class]
        raise InvalidEnumError(field_name, value, str(allowed), line_number) from None


def parse_line(line: str, line_number: int) -> OrderEvent:
    """Parse a single JSONL line into an OrderEvent.

    Args:
        line: JSONL line string
        line_number: Line number for error reporting

    Returns:
        OrderEvent object

    Raises:
        MissingFieldError: If a required field is missing
        InvalidFieldError: If a field has invalid format or value
        HISParserError: For other parsing errors
    """
    line = line.strip()
    if not line:
        raise HISParserError(f"Empty line at line {line_number}")

    try:
        data = json.loads(line)
    except json.JSONDecodeError as e:
        raise HISParserError(f"Invalid JSON at line {line_number}: {e}") from e

    # Validate required fields
    required_fields = [
        "order_id", "timestamp", "rule_result", "reviewer_id",
        "confirm_status", "dept", "patient_risk_level"
    ]
    for field in required_fields:
        if field not in data:
            raise MissingFieldError(field, line_number)
        if field in ["order_id", "reviewer_id", "dept"]:
            if not data[field] or not str(data[field]).strip():
                raise InvalidFieldError(field, str(data[field]), "cannot be empty", line_number)

    try:
        # Parse and validate timestamp
        timestamp = parse_timestamp(str(data["timestamp"]))

        # Parse and validate enum fields
        confirm_status = validate_enum_field(
            str(data["confirm_status"]), "confirm_status",
            ConfirmStatus, line_number
        )
        patient_risk_level = validate_enum_field(
            str(data["patient_risk_level"]), "patient_risk_level",
            PatientRiskLevel, line_number
        )

        # Build OrderEvent
        event = OrderEvent(
            order_id=str(data["order_id"]).strip(),
            timestamp=timestamp,
            rule_result=str(data["rule_result"]).strip().lower(),
            reviewer_id=str(data["reviewer_id"]).strip(),
            confirm_status=confirm_status,
            dept=str(data["dept"]).strip().upper(),
            patient_risk_level=patient_risk_level,
            drug_code=data.get("drug_code"),
            drug_name=data.get("drug_name"),
            order_type=data.get("order_type"),
        )
        return event

    except (InvalidFieldError, InvalidEnumError):
        raise
    except Exception as e:
        raise HISParserError(
            f"Failed to parse line {line_number}: {e}"
        ) from e


def parse_stream(stream: Iterator[str]) -> Iterator[OrderEvent]:
    """Parse a stream of JSONL lines into OrderEvent objects.

    Args:
        stream: Iterator yielding JSONL lines

    Yields:
        OrderEvent objects

    Raises:
        HISParserError: For parsing errors (skips bad lines in lenient mode)
    """
    for line_number, line in enumerate(stream, start=1):
        if not line.strip():
            continue
        try:
            yield parse_line(line, line_number)
        except HISParserError as e:
            logger.error("Error parsing line %d: %s", line_number, e)
            # In lenient mode, we log and continue
            # In strict mode, we would raise
            continue


def parse_file(file_path: str, lenient: bool = True) -> List[OrderEvent]:
    """Parse a JSONL file containing HIS order events.

    Args:
        file_path: Path to the JSONL file
        lenient: If True, skip invalid lines with logging; if False, raise on first error

    Returns:
        List of OrderEvent objects

    Raises:
        HISParserError: If file cannot be read or parsed (strict mode)
    """
    events = []
    errors = []

    with open(file_path, "r", encoding="utf-8") as f:
        for line_number, line in enumerate(f, start=1):
            if not line.strip():
                continue
            try:
                event = parse_line(line, line_number)
                events.append(event)
            except HISParserError as e:
                if lenient:
                    logger.warning("Skipping line %d: %s", line_number, e)
                    errors.append((line_number, str(e)))
                else:
                    raise

    if errors and not lenient:
        raise HISParserError(f"Found {len(errors)} parse errors, stopping")

    logger.info(
        "Parsed %d events from %s (%d errors)",
        len(events), file_path, len(errors)
    )
    return events


class HISParser:
    """Parser for HIS order log JSONL files with configurable validation."""

    def __init__(self, lenient: bool = True):
        """Initialize HIS parser.

        Args:
            lenient: If True, skip invalid lines; if False, raise on first error
        """
        self.lenient = lenient
        self.errors: List[tuple[int, str]] = []

    def parse(self, source) -> List[OrderEvent]:
        """Parse HIS order events from a source.

        Args:
            source: File path (str) or file-like object

        Returns:
            List of OrderEvent objects
        """
        if isinstance(source, str):
            return parse_file(source, self.lenient)
        else:
            # Assume file-like object
            events = []
            for line_number, line in enumerate(source, start=1):
                if not line.strip():
                    continue
                try:
                    event = parse_line(line, line_number)
                    events.append(event)
                except HISParserError as e:
                    if self.lenient:
                        logger.warning("Skipping line %d: %s", line_number, e)
                        self.errors.append((line_number, str(e)))
                    else:
                        raise
            return events

    def get_errors(self) -> List[tuple[int, str]]:
        """Get parsing errors from last parse operation.

        Returns:
            List of (line_number, error_message) tuples
        """
        return self.errors

    def clear_errors(self) -> None:
        """Clear parsing errors."""
        self.errors = []