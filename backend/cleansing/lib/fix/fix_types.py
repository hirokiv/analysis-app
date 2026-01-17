"""
Fix Types - 修正関連の型定義

FixRecommender と FixExecutor で共有される型を定義
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Any, Optional


class FixRiskLevel(Enum):
    """修正のリスクレベル"""
    SAFE = "safe"          # 安全（データ損失なし）
    LOW = "low"            # 低リスク（軽微な変更）
    MEDIUM = "medium"      # 中リスク（確認推奨）
    HIGH = "high"          # 高リスク（データ損失の可能性）


@dataclass
class FixRecommendation:
    """修正提案"""
    fix_id: str
    title: str
    description: str
    risk_level: FixRiskLevel
    operation: str
    params: Dict[str, Any] = field(default_factory=dict)

    # プレビュー関連
    can_preview: bool = True
    preview_rows: int = 5

    # 実行関連
    requires_confirmation: bool = False
    confirmation_message: Optional[str] = None

    # 影響範囲
    affected_column: Optional[str] = None
    estimated_changes: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "fix_id": self.fix_id,
            "title": self.title,
            "description": self.description,
            "risk_level": self.risk_level.value,
            "operation": self.operation,
            "params": self.params,
            "can_preview": self.can_preview,
            "requires_confirmation": self.requires_confirmation,
            "affected_column": self.affected_column,
            "estimated_changes": self.estimated_changes,
        }
