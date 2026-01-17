"""
Fix History - 修正履歴とアンドゥ機能

修正操作の履歴を管理し、アンドゥ/リドゥを可能にする
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from datetime import datetime
import pandas as pd
import copy


@dataclass
class FixHistoryEntry:
    """修正履歴エントリ"""
    timestamp: datetime
    operation: str
    column: Optional[str]
    params: Dict[str, Any]
    description: str

    # アンドゥ用のデータ
    df_before_hash: str  # DataFrameのハッシュ（軽量な識別用）
    affected_rows: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "timestamp": self.timestamp.isoformat(),
            "operation": self.operation,
            "column": self.column,
            "params": self.params,
            "description": self.description,
            "affected_rows": self.affected_rows,
        }


class FixHistory:
    """
    修正履歴マネージャー

    DataFrameのスナップショットを保持し、アンドゥ/リドゥを可能にする
    """

    MAX_HISTORY = 20  # 保持する最大履歴数

    def __init__(self):
        self.entries: List[FixHistoryEntry] = []
        self.snapshots: List[pd.DataFrame] = []  # DataFrameのスナップショット
        self.current_index: int = -1  # 現在位置（-1 = 履歴なし）

    def record(
        self,
        df_before: pd.DataFrame,
        df_after: pd.DataFrame,
        operation: str,
        column: Optional[str],
        params: Dict[str, Any],
        description: str = ""
    ):
        """修正を記録"""
        # 現在位置より後の履歴を削除（リドゥ履歴をクリア）
        if self.current_index < len(self.entries) - 1:
            self.entries = self.entries[:self.current_index + 1]
            self.snapshots = self.snapshots[:self.current_index + 2]  # +2 because snapshots include initial state

        # 変更行数を計算
        affected_rows = self._count_changes(df_before, df_after, column)

        # エントリを作成
        entry = FixHistoryEntry(
            timestamp=datetime.now(),
            operation=operation,
            column=column,
            params=params,
            description=description or f"{operation} on {column}",
            df_before_hash=str(hash(df_before.to_json())),
            affected_rows=affected_rows,
        )

        self.entries.append(entry)
        self.snapshots.append(df_after.copy())
        self.current_index = len(self.entries) - 1

        # 最大履歴数を超えた場合、古い履歴を削除
        if len(self.entries) > self.MAX_HISTORY:
            self.entries.pop(0)
            self.snapshots.pop(0)
            self.current_index -= 1

    def _count_changes(
        self,
        df_before: pd.DataFrame,
        df_after: pd.DataFrame,
        column: Optional[str]
    ) -> int:
        """変更された行数をカウント"""
        if column and column in df_before.columns and column in df_after.columns:
            # 特定列の変更をカウント
            try:
                changes = (df_before[column].astype(str) != df_after[column].astype(str)).sum()
                return int(changes)
            except:
                pass

        # 行数の変化
        return abs(len(df_after) - len(df_before))

    def can_undo(self) -> bool:
        """アンドゥ可能か"""
        return self.current_index >= 0

    def can_redo(self) -> bool:
        """リドゥ可能か"""
        return self.current_index < len(self.entries) - 1

    def undo(self, current_df: pd.DataFrame) -> Optional[pd.DataFrame]:
        """アンドゥを実行"""
        if not self.can_undo():
            return None

        # 初回のアンドゥ時、現在の状態を保存
        if self.current_index == len(self.entries) - 1:
            # 現在の状態がまだ保存されていない場合
            if len(self.snapshots) == len(self.entries):
                self.snapshots.append(current_df.copy())

        self.current_index -= 1

        if self.current_index < 0:
            # 初期状態に戻る（履歴の最初のスナップショットの前の状態）
            # この場合、最初のスナップショットを返す
            return self.snapshots[0].copy() if self.snapshots else current_df

        return self.snapshots[self.current_index].copy()

    def redo(self) -> Optional[pd.DataFrame]:
        """リドゥを実行"""
        if not self.can_redo():
            return None

        self.current_index += 1
        return self.snapshots[self.current_index].copy()

    def get_recent_entries(self, n: int = 10) -> List[FixHistoryEntry]:
        """最近の履歴エントリを取得"""
        start = max(0, len(self.entries) - n)
        return self.entries[start:]

    def get_all_entries(self) -> List[FixHistoryEntry]:
        """全履歴エントリを取得"""
        return self.entries.copy()

    def clear(self):
        """履歴をクリア"""
        self.entries = []
        self.snapshots = []
        self.current_index = -1

    def get_summary(self) -> Dict[str, Any]:
        """履歴サマリーを取得"""
        if not self.entries:
            return {
                "total_operations": 0,
                "total_affected_rows": 0,
                "operations_by_type": {},
                "columns_modified": [],
            }

        operations_by_type = {}
        columns_modified = set()
        total_affected = 0

        for entry in self.entries:
            op = entry.operation
            operations_by_type[op] = operations_by_type.get(op, 0) + 1
            if entry.column:
                columns_modified.add(entry.column)
            total_affected += entry.affected_rows

        return {
            "total_operations": len(self.entries),
            "total_affected_rows": total_affected,
            "operations_by_type": operations_by_type,
            "columns_modified": list(columns_modified),
            "can_undo": self.can_undo(),
            "can_redo": self.can_redo(),
            "current_position": self.current_index + 1,
            "total_history": len(self.entries),
        }


@dataclass
class BatchFixPlan:
    """一括修正プラン"""
    fixes: List[Dict[str, Any]] = field(default_factory=list)

    # サマリー情報
    total_fixes: int = 0
    safe_fixes: int = 0
    risky_fixes: int = 0
    estimated_changes: int = 0

    def add_fix(
        self,
        issue_type: str,
        column: str,
        operation: str,
        params: Dict[str, Any],
        risk_level: str,
        estimated_changes: int = 0
    ):
        """修正をプランに追加"""
        self.fixes.append({
            "issue_type": issue_type,
            "column": column,
            "operation": operation,
            "params": params,
            "risk_level": risk_level,
            "estimated_changes": estimated_changes,
        })

        self.total_fixes += 1
        if risk_level in ["safe", "low"]:
            self.safe_fixes += 1
        else:
            self.risky_fixes += 1
        self.estimated_changes += estimated_changes

    def get_safe_fixes(self) -> List[Dict[str, Any]]:
        """安全な修正のみ取得"""
        return [f for f in self.fixes if f["risk_level"] in ["safe", "low"]]

    def get_risky_fixes(self) -> List[Dict[str, Any]]:
        """リスクのある修正を取得"""
        return [f for f in self.fixes if f["risk_level"] not in ["safe", "low"]]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "fixes": self.fixes,
            "total_fixes": self.total_fixes,
            "safe_fixes": self.safe_fixes,
            "risky_fixes": self.risky_fixes,
            "estimated_changes": self.estimated_changes,
        }
