"""
RecipeManager - レシピ管理
"""

from typing import List, Optional
import json
from datetime import datetime


class RecipeManager:
    """レシピの作成・管理"""

    def __init__(self):
        self.steps: List[dict] = []
        self._step_counter = 0

    def add_step(
        self,
        action: str,
        column: str = None,
        params: dict = None
    ) -> dict:
        """ステップ追加"""
        self._step_counter += 1
        step = {
            "id": self._step_counter,
            "action": action,
            "column": column,
            "params": params or {},
            "added_at": datetime.now().isoformat()
        }
        self.steps.append(step)
        return step

    def remove_step(self, step_id: int) -> bool:
        """ステップ削除"""
        for i, step in enumerate(self.steps):
            if step["id"] == step_id:
                self.steps.pop(i)
                return True
        return False

    def update_step(self, step_id: int, **kwargs) -> bool:
        """ステップ更新"""
        for step in self.steps:
            if step["id"] == step_id:
                for key, value in kwargs.items():
                    if key != "id":
                        step[key] = value
                return True
        return False

    def get_step(self, step_id: int) -> Optional[dict]:
        """ステップ取得"""
        for step in self.steps:
            if step["id"] == step_id:
                return step
        return None

    def reorder_steps(self, step_ids: List[int]) -> bool:
        """ステップ並び替え"""
        id_to_step = {s["id"]: s for s in self.steps}
        try:
            self.steps = [id_to_step[sid] for sid in step_ids]
            return True
        except KeyError:
            return False

    def clear(self):
        """全ステップクリア"""
        self.steps = []
        self._step_counter = 0

    def pop(self) -> Optional[dict]:
        """最後のステップを削除して返す"""
        if self.steps:
            return self.steps.pop()
        return None

    def to_json(self, indent: int = 2) -> str:
        """JSON文字列に変換"""
        return json.dumps(self.steps, indent=indent, ensure_ascii=False)

    def from_json(self, json_str: str):
        """JSONから読み込み"""
        self.steps = json.loads(json_str)
        if self.steps:
            self._step_counter = max(s.get("id", 0) for s in self.steps)

    def from_list(self, steps: List[dict]):
        """リストから読み込み"""
        self.steps = steps.copy()
        if self.steps:
            self._step_counter = max(s.get("id", 0) for s in self.steps)

    def to_recipe_dict(
        self,
        name: str = None,
        description: str = None
    ) -> dict:
        """DB保存用の形式に変換"""
        return {
            "name": name or f"recipe_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "description": description,
            "steps": self.steps
        }

    def __len__(self) -> int:
        return len(self.steps)

    def __iter__(self):
        return iter(self.steps)


def format_step_description(step: dict) -> str:
    """ステップの説明文を生成"""
    action = step.get("action", "unknown")
    column = step.get("column", "")
    params = step.get("params", {})

    if action == "replace":
        old = params.get("old", "")
        new = params.get("new", "")
        return f"{column}: '{old}' → '{new}'"

    elif action == "fillna":
        method = params.get("method", "value")
        if method == "value":
            value = params.get("value", "")
            return f"{column}: 欠損を '{value}' で埋める"
        else:
            return f"{column}: 欠損を {method} で埋める"

    elif action == "drop_column":
        columns = params.get("columns", [column] if column else [])
        return f"列削除: {', '.join(columns)}"

    elif action == "cast_type":
        dtype = params.get("dtype", "")
        return f"{column}: 型を {dtype} に変換"

    elif action == "rename_column":
        new_name = params.get("new_name", "")
        return f"{column} → {new_name}"

    elif action == "filter_rows":
        condition = params.get("condition", "")
        keep = params.get("keep", True)
        if keep:
            return f"フィルタ: {condition}"
        else:
            return f"削除: {condition}"

    elif action == "apply_mapping":
        mappings = params.get("mappings", {})
        count = len(mappings)
        return f"{column}: {count}件のマッピングを適用"

    elif action == "trim":
        side = params.get("side", "both")
        return f"{column}: 空白除去 ({side})"

    elif action == "upper":
        return f"{column}: 大文字に変換"

    elif action == "lower":
        return f"{column}: 小文字に変換"

    elif action == "regex_replace":
        pattern = params.get("pattern", "")
        return f"{column}: 正規表現置換 ({pattern})"

    return f"{action}: {column}"
