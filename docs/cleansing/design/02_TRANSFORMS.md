# 変換操作 詳細設計書

## 概要

データクレンジングで使用する変換操作の仕様。各操作はレシピ（steps配列）として記録され、再実行可能。

---

## 変換操作一覧

### Phase 1 (MVP)

| アクション | 説明 | 優先度 |
|-----------|------|--------|
| `replace` | 値の置換 | 必須 |
| `fillna` | 欠損値埋め | 必須 |
| `drop_column` | 列削除 | 必須 |
| `cast_type` | 型変換 | 必須 |
| `rename_column` | 列名変更 | 高 |
| `filter_rows` | 行フィルタ | 中 |

### Phase 2 (高度)

| アクション | 説明 | 優先度 |
|-----------|------|--------|
| `regex_replace` | 正規表現置換 | 高 |
| `apply_mapping` | マッピング適用 | 高 |
| `trim` | 空白除去 | 中 |
| `upper` / `lower` | 大文字/小文字変換 | 中 |
| `extract_date_part` | 日付要素抽出 | 中 |
| `conditional_replace` | 条件付き置換 | 低 |

---

## 操作詳細仕様

### 1. replace - 値の置換

**用途:** 特定の値を別の値に置換

```json
{
  "id": 1,
  "action": "replace",
  "column": "device",
  "params": {
    "old": "sp",
    "new": "Mobile"
  }
}
```

**Pandas実装:**
```python
def apply_replace(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    df = df.copy()
    df[column] = df[column].replace(params["old"], params["new"])
    return df
```

**影響行数計算:**
```python
affected = (df[column] == params["old"]).sum()
```

---

### 2. fillna - 欠損値埋め

**用途:** NULL/NaN値を埋める

```json
{
  "id": 2,
  "action": "fillna",
  "column": "age",
  "params": {
    "method": "median"  // "value", "mean", "median", "mode", "ffill", "bfill"
  }
}
```

**value指定の場合:**
```json
{
  "action": "fillna",
  "column": "category",
  "params": {
    "method": "value",
    "value": "Unknown"
  }
}
```

**Pandas実装:**
```python
def apply_fillna(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    df = df.copy()
    method = params.get("method", "value")

    if method == "value":
        df[column] = df[column].fillna(params["value"])
    elif method == "mean":
        df[column] = df[column].fillna(df[column].mean())
    elif method == "median":
        df[column] = df[column].fillna(df[column].median())
    elif method == "mode":
        mode_val = df[column].mode()
        if len(mode_val) > 0:
            df[column] = df[column].fillna(mode_val[0])
    elif method == "ffill":
        df[column] = df[column].ffill()
    elif method == "bfill":
        df[column] = df[column].bfill()

    return df
```

---

### 3. drop_column - 列削除

**用途:** 不要な列を削除

```json
{
  "id": 3,
  "action": "drop_column",
  "column": "unused_col",
  "params": {}
}
```

**複数列削除:**
```json
{
  "action": "drop_column",
  "column": null,
  "params": {
    "columns": ["col1", "col2", "col3"]
  }
}
```

**Pandas実装:**
```python
def apply_drop_column(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    df = df.copy()
    columns = params.get("columns", [column] if column else [])
    return df.drop(columns=columns, errors='ignore')
```

---

### 4. cast_type - 型変換

**用途:** データ型を変換

```json
{
  "id": 4,
  "action": "cast_type",
  "column": "user_id",
  "params": {
    "dtype": "int64"  // "int64", "float64", "str", "datetime", "category"
  }
}
```

**datetime変換オプション:**
```json
{
  "action": "cast_type",
  "column": "created_at",
  "params": {
    "dtype": "datetime",
    "format": "%Y-%m-%d"
  }
}
```

**Pandas実装:**
```python
def apply_cast_type(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    df = df.copy()
    dtype = params["dtype"]

    if dtype == "datetime":
        fmt = params.get("format")
        df[column] = pd.to_datetime(df[column], format=fmt, errors='coerce')
    elif dtype == "category":
        df[column] = df[column].astype('category')
    elif dtype in ("int64", "float64"):
        df[column] = pd.to_numeric(df[column], errors='coerce').astype(dtype)
    else:
        df[column] = df[column].astype(dtype)

    return df
```

---

### 5. rename_column - 列名変更

**用途:** 列名を変更

```json
{
  "id": 5,
  "action": "rename_column",
  "column": "pref",
  "params": {
    "new_name": "prefecture"
  }
}
```

**Pandas実装:**
```python
def apply_rename_column(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    return df.rename(columns={column: params["new_name"]})
```

---

### 6. filter_rows - 行フィルタ

**用途:** 条件に合う行のみ残す

```json
{
  "id": 6,
  "action": "filter_rows",
  "column": null,
  "params": {
    "condition": "age >= 18",
    "keep": true  // true: 条件に合う行を残す, false: 条件に合う行を削除
  }
}
```

**Pandas実装:**
```python
def apply_filter_rows(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    condition = params["condition"]
    keep = params.get("keep", True)

    mask = df.eval(condition)
    if not keep:
        mask = ~mask

    return df[mask].reset_index(drop=True)
```

---

### 7. regex_replace - 正規表現置換

**用途:** 正規表現パターンで置換

```json
{
  "id": 7,
  "action": "regex_replace",
  "column": "phone",
  "params": {
    "pattern": "[^0-9]",
    "replacement": ""
  }
}
```

**Pandas実装:**
```python
def apply_regex_replace(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    df = df.copy()
    df[column] = df[column].str.replace(
        params["pattern"],
        params["replacement"],
        regex=True
    )
    return df
```

---

### 8. apply_mapping - マッピング適用

**用途:** 定義済みマッピングを一括適用

```json
{
  "id": 8,
  "action": "apply_mapping",
  "column": "device",
  "params": {
    "mapping_id": "uuid-of-mapping",
    // または直接指定
    "mappings": {
      "sp": "Mobile",
      "PC": "Desktop"
    }
  }
}
```

**Pandas実装:**
```python
def apply_mapping(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    df = df.copy()
    mappings = params.get("mappings", {})
    df[column] = df[column].replace(mappings)
    return df
```

---

### 9. trim - 空白除去

**用途:** 文字列の前後空白を除去

```json
{
  "id": 9,
  "action": "trim",
  "column": "name",
  "params": {
    "side": "both"  // "both", "left", "right"
  }
}
```

**Pandas実装:**
```python
def apply_trim(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    df = df.copy()
    side = params.get("side", "both")

    if side == "both":
        df[column] = df[column].str.strip()
    elif side == "left":
        df[column] = df[column].str.lstrip()
    elif side == "right":
        df[column] = df[column].str.rstrip()

    return df
```

---

### 10. upper / lower - 大文字小文字変換

```json
{
  "action": "upper",
  "column": "code",
  "params": {}
}
```

```python
def apply_upper(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    df = df.copy()
    df[column] = df[column].str.upper()
    return df

def apply_lower(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    df = df.copy()
    df[column] = df[column].str.lower()
    return df
```

---

## TransformEngine クラス設計

```python
# backend/cleansing/lib/transforms.py

from typing import List, Callable, Tuple
import pandas as pd
from datetime import datetime
import time

class TransformEngine:
    """変換操作の実行エンジン"""

    # アクション名と関数のマッピング
    ACTIONS: dict[str, Callable] = {
        "replace": apply_replace,
        "fillna": apply_fillna,
        "drop_column": apply_drop_column,
        "cast_type": apply_cast_type,
        "rename_column": apply_rename_column,
        "filter_rows": apply_filter_rows,
        "regex_replace": apply_regex_replace,
        "apply_mapping": apply_mapping,
        "trim": apply_trim,
        "upper": apply_upper,
        "lower": apply_lower,
    }

    def __init__(self):
        self.execution_log = []

    def apply_step(
        self,
        df: pd.DataFrame,
        step: dict
    ) -> Tuple[pd.DataFrame, int]:
        """
        単一ステップを適用

        Returns:
            (変換後df, 影響行数)
        """
        action = step["action"]
        column = step.get("column")
        params = step.get("params", {})

        if action not in self.ACTIONS:
            raise ValueError(f"Unknown action: {action}")

        rows_before = len(df)
        func = self.ACTIONS[action]
        df_result = func(df, column, params)

        # 影響行数計算（アクションによって異なる）
        affected = self._calc_affected_rows(
            df, df_result, action, column, params
        )

        return df_result, affected

    def apply_recipe(
        self,
        df: pd.DataFrame,
        steps: List[dict]
    ) -> Tuple[pd.DataFrame, dict]:
        """
        レシピ（複数ステップ）を適用

        Returns:
            (変換後df, 実行結果サマリー)
        """
        start_time = time.time()
        total_affected = 0
        errors = []
        step_results = []

        df_current = df.copy()

        for step in steps:
            step_id = step.get("id", "?")
            try:
                df_current, affected = self.apply_step(df_current, step)
                total_affected += affected
                step_results.append({
                    "step_id": step_id,
                    "action": step["action"],
                    "status": "success",
                    "affected": affected
                })
            except Exception as e:
                errors.append({
                    "step_id": step_id,
                    "action": step.get("action"),
                    "error": str(e)
                })
                step_results.append({
                    "step_id": step_id,
                    "action": step.get("action"),
                    "status": "failed",
                    "error": str(e)
                })

        execution_time_ms = int((time.time() - start_time) * 1000)

        summary = {
            "rows_processed": len(df),
            "rows_affected": total_affected,
            "rows_output": len(df_current),
            "execution_time_ms": execution_time_ms,
            "status": "failed" if errors else "success",
            "errors": errors,
            "step_results": step_results
        }

        return df_current, summary

    def _calc_affected_rows(
        self,
        df_before: pd.DataFrame,
        df_after: pd.DataFrame,
        action: str,
        column: str,
        params: dict
    ) -> int:
        """アクション別の影響行数計算"""
        if action == "filter_rows":
            return len(df_before) - len(df_after)
        elif action == "drop_column":
            return len(df_before)  # 全行に影響
        elif action == "replace":
            return (df_before[column] == params["old"]).sum()
        elif action == "fillna":
            return df_before[column].isnull().sum()
        elif action in ("trim", "upper", "lower", "regex_replace"):
            # 文字列操作は変化した行をカウント
            if column in df_before.columns and column in df_after.columns:
                return (df_before[column] != df_after[column]).sum()
        return 0

    def validate_step(self, step: dict, df: pd.DataFrame) -> List[str]:
        """ステップの検証"""
        errors = []

        action = step.get("action")
        if not action:
            errors.append("action is required")
            return errors

        if action not in self.ACTIONS:
            errors.append(f"Unknown action: {action}")
            return errors

        column = step.get("column")
        if action not in ("filter_rows", "drop_column") and column:
            if column not in df.columns:
                errors.append(f"Column not found: {column}")

        return errors
```

---

## RecipeManager クラス設計

```python
# backend/cleansing/lib/recipe.py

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
                step.update(kwargs)
                return True
        return False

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

    def to_json(self, indent: int = 2) -> str:
        """JSON文字列に変換"""
        return json.dumps(self.steps, indent=indent, ensure_ascii=False)

    def from_json(self, json_str: str):
        """JSONから読み込み"""
        self.steps = json.loads(json_str)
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
```

---

## セッション状態での利用

```python
# Streamlit session_state との連携

import streamlit as st

def init_recipe_state():
    """レシピ関連のセッション状態初期化"""
    if "recipe_manager" not in st.session_state:
        st.session_state.recipe_manager = RecipeManager()
    if "transform_engine" not in st.session_state:
        st.session_state.transform_engine = TransformEngine()
    if "df_history" not in st.session_state:
        st.session_state.df_history = []  # Undo用履歴

def apply_and_record(step: dict):
    """変換を適用してレシピに記録"""
    df = st.session_state.cleansing_df

    # Undo用に現在の状態を保存
    st.session_state.df_history.append(df.copy())

    # 変換適用
    engine = st.session_state.transform_engine
    df_new, affected = engine.apply_step(df, step)

    # 状態更新
    st.session_state.cleansing_df = df_new
    st.session_state.recipe_manager.add_step(**step)

    return affected

def undo_last():
    """最後の操作をUndo"""
    if st.session_state.df_history:
        st.session_state.cleansing_df = st.session_state.df_history.pop()
        if st.session_state.recipe_manager.steps:
            st.session_state.recipe_manager.steps.pop()
        return True
    return False
```

---

## 次のドキュメント

→ [03_DRIFT_DETECTION.md](03_DRIFT_DETECTION.md) - ドリフト検出仕様
