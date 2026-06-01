"""宽限期配置模块。

定义签字豁免的宽限期配置结构。
"""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class GracePeriodConfig:
    """宽限期配置。

    Attributes:
        enabled: 是否启用宽限期机制
        max_delay_minutes: 允许延迟确认的最大时长（分钟）
        max_delay_hours: 允许延迟确认的最大时长（小时），优先于 minutes
        reason_required: 延迟签字是否必须提供原因说明
        approver_required: 是否需要上级医师确认
    """
    enabled: bool = False
    max_delay_minutes: int = 30
    max_delay_hours: Optional[int] = None
    reason_required: bool = False
    approver_required: bool = False
    # 豁免优先级：grace > timeout（当同一事件既超时又豁免时）
    grace_takes_precedence: bool = True

    def get_max_delay_minutes(self) -> int:
        """获取最大延迟时长（统一转换为分钟）。"""
        if self.max_delay_hours is not None:
            return self.max_delay_hours * 60
        return self.max_delay_minutes

    def is_within_grace(self, delay_minutes: int) -> bool:
        """判断延迟是否在宽限期内。"""
        if not self.enabled:
            return False
        return delay_minutes <= self.get_max_delay_minutes()

    def to_dict(self) -> dict:
        return {
            "enabled": self.enabled,
            "max_delay_minutes": self.max_delay_minutes,
            "max_delay_hours": self.max_delay_hours,
            "reason_required": self.reason_required,
            "approver_required": self.approver_required,
            "grace_takes_precedence": self.grace_takes_precedence,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "GracePeriodConfig":
        return cls(
            enabled=data.get("enabled", False),
            max_delay_minutes=data.get("max_delay_minutes", 30),
            max_delay_hours=data.get("max_delay_hours"),
            reason_required=data.get("reason_required", False),
            approver_required=data.get("approver_required", False),
            grace_takes_precedence=data.get("grace_takes_precedence", True),
        )


# 默认配置
DEFAULT_GRACE_PERIOD = GracePeriodConfig(
    enabled=True,
    max_delay_minutes=30,
    reason_required=True,
    approver_required=True,
    grace_takes_precedence=True,
)
