"""
データ前処理・シリアライズ関数
"""
import pickle
import base64
import pandas as pd
import numpy as np


def serialize_model(model) -> str | None:
    """MLモデルをBase64文字列にシリアライズ"""
    if model is None:
        return None
    try:
        return base64.b64encode(pickle.dumps(model)).decode('utf-8')
    except Exception:
        return None


def deserialize_model(model_str: str):
    """Base64文字列からMLモデルをデシリアライズ"""
    if model_str is None:
        return None
    try:
        return pickle.loads(base64.b64decode(model_str.encode('utf-8')))
    except Exception:
        return None


def df_to_json(df: pd.DataFrame) -> dict | None:
    """DataFrameをJSON形式に変換"""
    if df is None:
        return None
    try:
        return {
            "data": df.to_dict(orient='records'),
            "columns": list(df.columns)
        }
    except Exception:
        return None


def json_to_df(data: dict) -> pd.DataFrame | None:
    """JSONからDataFrameを復元"""
    if data is None:
        return None
    try:
        df = pd.DataFrame(data["data"])
        # 列の順序を保持
        if "columns" in data:
            df = df[data["columns"]]
        return df
    except Exception:
        return None


def apply_truncate_percentile(df: pd.DataFrame, columns: list, lower_pct: float, upper_pct: float) -> tuple:
    """
    パーセンタイルでデータをトランケート

    Returns:
        (df_truncated, truncate_info)
    """
    from datetime import datetime

    df_truncated = df.copy()
    truncate_info = {
        "timestamp": datetime.now().isoformat(),
        "method": "percentile",
        "lower_percentile": lower_pct,
        "upper_percentile": upper_pct,
        "columns": {},
        "rows_before": len(df),
    }

    for col in columns:
        lower_val = df[col].quantile(lower_pct / 100)
        upper_val = df[col].quantile(upper_pct / 100)
        truncate_info["columns"][col] = {
            "lower_value": float(lower_val),
            "upper_value": float(upper_val),
            "original_min": float(df[col].min()),
            "original_max": float(df[col].max())
        }
        df_truncated = df_truncated[
            (df_truncated[col] >= lower_val) & (df_truncated[col] <= upper_val)
        ]

    truncate_info["rows_after"] = len(df_truncated)
    truncate_info["rows_removed"] = len(df) - len(df_truncated)

    return df_truncated, truncate_info


def apply_truncate_manual(df: pd.DataFrame, ranges: dict) -> tuple:
    """
    手動指定の範囲でデータをトランケート

    Returns:
        (df_truncated, truncate_info)
    """
    from datetime import datetime

    df_truncated = df.copy()
    truncate_info = {
        "timestamp": datetime.now().isoformat(),
        "method": "min_max",
        "columns": {},
        "rows_before": len(df),
    }

    for col, (min_val, max_val) in ranges.items():
        truncate_info["columns"][col] = {
            "lower_value": float(min_val),
            "upper_value": float(max_val),
            "original_min": float(df[col].min()),
            "original_max": float(df[col].max())
        }
        df_truncated = df_truncated[
            (df_truncated[col] >= min_val) & (df_truncated[col] <= max_val)
        ]

    truncate_info["rows_after"] = len(df_truncated)
    truncate_info["rows_removed"] = len(df) - len(df_truncated)

    return df_truncated, truncate_info


def apply_dummy_encoding(df: pd.DataFrame, columns: list, drop_first: bool = True, prefix_sep: str = "_") -> pd.DataFrame:
    """カテゴリカル変数をダミー変数化"""
    return pd.get_dummies(
        df,
        columns=columns,
        drop_first=drop_first,
        prefix_sep=prefix_sep
    )


def detect_categorical_columns(df: pd.DataFrame, target: str = None, max_unique: int = 10) -> tuple[list, list]:
    """
    カテゴリカル変数を検出

    Returns:
        (文字列型の列, 低カーディナリティの数値列)
    """
    # 文字列型（object/category）
    categorical_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()

    # ユニーク数が少ない数値列
    numeric_cols = df.select_dtypes(include=['int64', 'int32', 'float64']).columns
    low_cardinality_numeric = [
        col for col in numeric_cols
        if df[col].nunique() <= max_unique and col != target
    ]

    return categorical_cols, low_cardinality_numeric
