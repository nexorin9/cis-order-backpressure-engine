"""延迟签字处理模块。

处理签字豁免场景，判断是否在宽限期内，写入不同类型的审计日志。
"""
from datetime import datetime, timedelta
from typing import Optional, Callable, Dict, Any

from .grace_period import GracePeriodConfig, DEFAULT_GRACE_PERIOD


class GraceHandler:
    """处理延迟签字场景的类。

    Attributes:
        config: 宽限期配置
        audit_callback: 审计日志回调函数
    """

    def __init__(
        self,
        config: Optional[GracePeriodConfig] = None,
        audit_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    ):
        self.config = config or DEFAULT_GRACE_PERIOD
        self.audit_callback = audit_callback

    def check_grace_and_handle(
        self,
        original_deadline: datetime,
        actual_sign_time: datetime,
        order_id: str,
        actor: str,
        reason: Optional[str] = None,
        approver: Optional[str] = None,
    ) -> Dict[str, Any]:
        """检查延迟签字是否在宽限期内，处理并返回结果。

        Args:
            original_deadline: 原始截止时间
            actual_sign_time: 实际签字时间
            order_id: 医嘱ID
            actor: 执行操作的审核人
            reason: 延迟签字原因（可选）
            approver: 上级医师确认（可选）

        Returns:
            包含处理结果的字典，包含 event_type/action/is_grace 等字段
        """
        delay_minutes = int((actual_sign_time - original_deadline).total_seconds() / 60)
        is_grace = self.config.is_within_grace(delay_minutes)

        if is_grace:
            # 在宽限期内，写入豁免审计日志
            event_type = "grace_confirmed"
            action = "grace_extension_applied"
            result = f"Delay {delay_minutes}min within grace period; recorded as grace."
        else:
            # 超出宽限期，写入超时审计日志
            event_type = "timeout"
            action = "grace_expired"
            result = f"Delay {delay_minutes}min exceeded grace {self.config.get_max_delay_minutes()}min; recorded as timeout."

        audit_entry = {
            "event_type": event_type,
            "order_id": order_id,
            "actor": actor,
            "timestamp": actual_sign_time.isoformat(),
            "action": action,
            "result": result,
            "delay_minutes": delay_minutes,
            "is_grace": is_grace,
        }

        if reason:
            audit_entry["reason"] = reason
        if approver:
            audit_entry["approver"] = approver

        if self.audit_callback:
            self.audit_callback(audit_entry)

        return audit_entry

    def resolve_conflict(
        self,
        has_timeout: bool,
        has_grace: bool,
        grace_config: Optional[GracePeriodConfig] = None,
    ) -> str:
        """解决同一事件既超时又豁免时的优先级冲突。

        Args:
            has_timeout: 是否已触发超时
            has_grace: 是否存在豁免记录
            grace_config: 宽限期配置（默认为类属性配置）

        Returns:
            最终的 event_type
        """
        cfg = grace_config or self.config
        if has_timeout and has_grace:
            if cfg.grace_takes_precedence:
                return "grace_confirmed"
            else:
                return "timeout"
        elif has_timeout:
            return "timeout"
        elif has_grace:
            return "grace_confirmed"
        else:
            return "unknown"

    def get_grace_status(self, delay_minutes: int) -> Dict[str, Any]:
        """获取宽限期状态信息。

        Args:
            delay_minutes: 延迟分钟数

        Returns:
            包含状态信息的字典
        """
        max_delay = self.config.get_max_delay_minutes()
        return {
            "delay_minutes": delay_minutes,
            "max_delay_minutes": max_delay,
            "is_within_grace": self.config.is_within_grace(delay_minutes),
            "excess_minutes": max(0, delay_minutes - max_delay),
        }
