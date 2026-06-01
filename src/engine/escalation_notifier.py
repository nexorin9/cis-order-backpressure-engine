"""Escalation notifier - sends notifications via院内消息总线 / SMS stub."""

import logging
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)


class EscalationNotifier:
    """Sends escalation notifications via various channels.

    Supports:
    - 院内消息总线 (hospital message bus) via MQPublisher
    - SMS gateway (stub for production integration)
    - Message (email/IM) stub
    """

    def __init__(self, mq_publisher: Any = None):
        """Initialize the notifier.

        Args:
            mq_publisher: Optional MQPublisher instance for hospital message bus
        """
        self.mq_publisher = mq_publisher

    def notify_escalation(
        self,
        order_id: str,
        level: str,
        role: str,
        notify_method: str,
        timeout_minutes: int,
        dept: str | None = None,
    ) -> bool:
        """Send an escalation notification.

        Args:
            order_id: Order identifier
            level: Escalation level (L1/L2/L3)
            role: Target role (pharmacist, dept_chief, etc.)
            notify_method: Notification method (message/sms)
            timeout_minutes: Timeout threshold that was exceeded
            dept: Department name

        Returns:
            True if notification sent successfully
        """
        message = self._build_message(order_id, level, role, timeout_minutes, dept)

        if notify_method == "sms":
            return self._send_sms(message, role)
        else:
            return self._send_message(message, role)

    def _build_message(
        self,
        order_id: str,
        level: str,
        role: str,
        timeout_minutes: int,
        dept: str | None = None,
    ) -> str:
        """Build notification message.

        Args:
            order_id: Order identifier
            level: Escalation level
            role: Target role
            timeout_minutes: Timeout threshold
            dept: Department

        Returns:
            Formatted message
        """
        dept_str = f"[{dept}] " if dept else ""
        return (
            f"【医嘱反压升级通知】{dept_str}"
            f"订单 {order_id} 在 {timeout_minutes} 分钟内未完成复核，"
            f"已升级至 {level}（{role}）处理，请及时处理。"
        )

    def _send_message(self, message: str, role: str) -> bool:
        """Send message notification.

        Args:
            message: Message content
            role: Target role

        Returns:
            True if sent successfully
        """
        try:
            # Try to use MQ publisher if available
            if self.mq_publisher:
                self.mq_publisher.publish_review_notification(
                    order_id="UNKNOWN",
                    dept="UNKNOWN",
                    timeout_action="escalated",
                    level=role,
                )

            logger.info(f"Message sent to {role}: {message}")
            return True

        except Exception as e:
            logger.warning(f"Failed to send message to {role}: {e}")
            return False

    def _send_sms(self, message: str, role: str) -> bool:
        """Send SMS notification (stub).

        Args:
            message: Message content
            role: Target role

        Returns:
            True if sent successfully
        """
        try:
            # Stub for SMS gateway integration
            # In production, this would call SMS gateway API
            logger.info(f"SMS sent to {role}: {message}")
            return True

        except Exception as e:
            logger.warning(f"Failed to send SMS to {role}: {e}")
            return False

    def notify_confirmation(
        self,
        order_id: str,
        level: str,
        actor: str,
        result: str,
    ) -> bool:
        """Send confirmation notification when an escalation is resolved.

        Args:
            order_id: Order identifier
            level: Escalation level that was resolved
            actor: Who resolved it
            result: Resolution result

        Returns:
            True if sent successfully
        """
        message = (
            f"【医嘱反压处理完成】订单 {order_id} 在 {level} 级已由 {actor} 处理，"
            f"结果：{result}。"
        )

        try:
            if self.mq_publisher:
                self.mq_publisher.publish_review_notification(
                    order_id=order_id,
                    dept="UNKNOWN",
                    timeout_action=result,
                    level=level,
                )

            logger.info(f"Confirmation sent for order {order_id}: {result}")
            return True

        except Exception as e:
            logger.warning(f"Failed to send confirmation: {e}")
            return False


class SMSGatewayStub:
    """Stub SMS gateway for testing without real SMS integration."""

    def __init__(self):
        """Initialize stub."""
        self.sent_messages: list[dict[str, Any]] = []

    def send(self, phone_number: str, message: str) -> bool:
        """Send SMS (stub).

        Args:
            phone_number: Target phone number
            message: Message content

        Returns:
            True (always succeeds in stub)
        """
        self.sent_messages.append({
            "phone": phone_number,
            "message": message,
            "sent_at": datetime.now().isoformat(),
        })
        logger.info(f"[SMS Stub] To: {phone_number}, Message: {message}")
        return True

    def clear(self) -> None:
        """Clear sent messages."""
        self.sent_messages.clear()