"""
TransformEngine - データ変換エンジン
"""

from typing import List, Callable, Tuple, Any
import pandas as pd
import time


def apply_replace(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    """値の置換"""
    df = df.copy()
    df[column] = df[column].replace(params["old"], params["new"])
    return df


def apply_fillna(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    """欠損値埋め"""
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


def apply_drop_column(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    """列削除"""
    df = df.copy()
    columns = params.get("columns", [column] if column else [])
    return df.drop(columns=columns, errors='ignore')


def apply_cast_type(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    """型変換"""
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


def apply_rename_column(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    """列名変更"""
    return df.rename(columns={column: params["new_name"]})


def apply_filter_rows(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    """行フィルタ"""
    condition = params["condition"]
    keep = params.get("keep", True)

    mask = df.eval(condition)
    if not keep:
        mask = ~mask

    return df[mask].reset_index(drop=True)


def apply_regex_replace(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    """正規表現置換"""
    df = df.copy()
    df[column] = df[column].astype(str).str.replace(
        params["pattern"],
        params["replacement"],
        regex=True
    )
    return df


def apply_mapping(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    """マッピング適用"""
    df = df.copy()
    mappings = params.get("mappings", {})
    df[column] = df[column].replace(mappings)
    return df


def apply_trim(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    """空白除去"""
    df = df.copy()
    side = params.get("side", "both")

    if side == "both":
        df[column] = df[column].astype(str).str.strip()
    elif side == "left":
        df[column] = df[column].astype(str).str.lstrip()
    elif side == "right":
        df[column] = df[column].astype(str).str.rstrip()

    return df


def apply_upper(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    """大文字変換"""
    df = df.copy()
    df[column] = df[column].astype(str).str.upper()
    return df


def apply_lower(df: pd.DataFrame, column: str, params: dict) -> pd.DataFrame:
    """小文字変換"""
    df = df.copy()
    df[column] = df[column].astype(str).str.lower()
    return df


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

        func = self.ACTIONS[action]
        df_result = func(df, column, params)

        # 影響行数計算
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
            return len(df_before)
        elif action == "replace":
            if column and column in df_before.columns:
                return int((df_before[column] == params.get("old")).sum())
        elif action == "fillna":
            if column and column in df_before.columns:
                return int(df_before[column].isnull().sum())
        elif action == "apply_mapping":
            if column and column in df_before.columns:
                mappings = params.get("mappings", {})
                return int(df_before[column].isin(mappings.keys()).sum())
        elif action in ("trim", "upper", "lower", "regex_replace"):
            if column and column in df_before.columns and column in df_after.columns:
                return int((df_before[column].astype(str) != df_after[column].astype(str)).sum())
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

    @classmethod
    def get_available_actions(cls) -> List[str]:
        """利用可能なアクション一覧"""
        return list(cls.ACTIONS.keys())
