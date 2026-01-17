"""
Fix Executor - 修正の実行

修正提案を実際にDataFrameに適用する
"""

from typing import Dict
import pandas as pd
import numpy as np

from .fix_types import FixRecommendation


class FixExecutor:
    """
    修正を実行するクラス
    """

    def __init__(self, df: pd.DataFrame):
        self.df = df.copy()

    def execute(self, recommendation: FixRecommendation) -> pd.DataFrame:
        """修正を実行"""
        operation = recommendation.operation
        params = recommendation.params

        executors = {
            "trim": self._execute_trim,
            "trim_fullwidth": self._execute_trim_fullwidth,
            "remove_invisible": self._execute_remove_invisible,
            "mask_pii": self._execute_mask_pii,
            "mask_pii_type": self._execute_mask_pii_type,
            "apply_mapping": self._execute_apply_mapping,
            "standardize_date": self._execute_standardize_date,
            "convert_to_datetime": self._execute_convert_to_datetime,
            "nullify_invalid_dates": self._execute_nullify_invalid_dates,
            "convert_to_numeric": self._execute_convert_to_numeric,
            "replace_invalid_numeric": self._execute_replace_invalid_numeric,
            "filter_numeric": self._execute_filter_numeric,
            "fill_na": self._execute_fill_na,
            "drop_na": self._execute_drop_na,
            "drop_column": self._execute_drop_column,
            "clip": self._execute_clip,
            "nullify_outliers": self._execute_nullify_outliers,
            "filter_range": self._execute_filter_range,
            "filter_values": self._execute_filter_values,
            "group_rare_values": self._execute_group_rare_values,
            "keep_top_n": self._execute_keep_top_n,
            "none": lambda p: self.df,
        }

        executor = executors.get(operation)
        if executor:
            self.df = executor(params)
        return self.df

    # ========== Type Conversion Helpers ==========

    def _to_python_type(self, val):
        """numpy型をPython標準型に変換"""
        if pd.isna(val):
            return None
        # numpy.str_ は str() で明示的に変換
        if isinstance(val, np.str_):
            return str(val)
        # numpy.bytes_ も変換
        if isinstance(val, np.bytes_):
            return val.decode('utf-8', errors='replace')
        # pandas Timestamp を文字列に
        if isinstance(val, pd.Timestamp):
            return str(val)
        # その他の numpy scalar
        if hasattr(val, 'item'):
            return val.item()
        return val

    def _series_to_list(self, series: pd.Series) -> list:
        """SeriesをPython標準型のリストに変換"""
        return [self._to_python_type(v) for v in series]

    # ========== Preview Methods ==========

    def preview(self, recommendation: FixRecommendation, n_rows: int = 5) -> pd.DataFrame:
        """修正のプレビュー（変更前後の比較）"""
        col = recommendation.params.get("column")
        operation = recommendation.operation

        # 行削除系の操作は削除される行をプレビュー
        row_filter_operations = ["filter_values", "filter_range", "filter_numeric", "drop_na"]
        if operation in row_filter_operations:
            return self._preview_row_filter(recommendation, n_rows)

        # 列削除の場合
        if operation == "drop_column":
            return self._preview_drop_column(recommendation, n_rows)

        if not col or col not in self.df.columns:
            return pd.DataFrame()

        # 変更対象の行を特定（値変更系の操作）
        original_df = self.df.copy()
        original = original_df[col].copy()
        modified_df = self.execute(recommendation)
        modified = modified_df[col] if col in modified_df.columns else pd.Series()

        # 行数が同じ場合のみ比較
        if len(modified) == len(original):
            changed_mask = original.astype(str) != modified.astype(str)
            changed_indices = changed_mask[changed_mask].index[:n_rows]

            preview_df = pd.DataFrame({
                "行番号": list(changed_indices),
                "変更前": self._series_to_list(original.loc[changed_indices]),
                "変更後": self._series_to_list(modified.loc[changed_indices]),
            })
            return preview_df

        return pd.DataFrame()

    def _preview_row_filter(self, recommendation: FixRecommendation, n_rows: int = 5) -> pd.DataFrame:
        """行削除系操作のプレビュー（削除される行を表示）"""
        col = recommendation.params.get("column")
        operation = recommendation.operation
        params = recommendation.params

        if not col or col not in self.df.columns:
            return pd.DataFrame()

        # 削除される行を特定
        if operation == "filter_values":
            exclude_values = params.get("exclude_values", [])
            deleted_mask = self.df[col].isin(exclude_values)
        elif operation == "filter_range":
            min_val = params.get("min")
            max_val = params.get("max")
            deleted_mask = pd.Series([False] * len(self.df))
            if min_val is not None:
                deleted_mask |= self.df[col] < min_val
            if max_val is not None:
                deleted_mask |= self.df[col] > max_val
        elif operation == "filter_numeric":
            numeric = pd.to_numeric(self.df[col], errors='coerce')
            deleted_mask = numeric.isna()
        elif operation == "drop_na":
            deleted_mask = self.df[col].isna()
        else:
            return pd.DataFrame()

        deleted_indices = deleted_mask[deleted_mask].index[:n_rows]

        if len(deleted_indices) == 0:
            return pd.DataFrame()

        preview_df = pd.DataFrame({
            "行番号": list(deleted_indices),
            "削除される値": self._series_to_list(self.df.loc[deleted_indices, col]),
            "状態": ["削除"] * len(deleted_indices),
        })

        # 削除される総行数を追加情報として含める
        total_deleted = int(deleted_mask.sum())
        if total_deleted > n_rows:
            preview_df = pd.concat([
                preview_df,
                pd.DataFrame({
                    "行番号": ["..."],
                    "削除される値": [f"他 {total_deleted - n_rows} 行"],
                    "状態": [""],
                })
            ], ignore_index=True)

        return preview_df

    def _preview_drop_column(self, recommendation: FixRecommendation, n_rows: int = 5) -> pd.DataFrame:
        """列削除のプレビュー"""
        col = recommendation.params.get("column")
        if not col or col not in self.df.columns:
            return pd.DataFrame()

        # 列のサンプルデータを表示
        sample_values = self.df[col].head(n_rows)
        preview_df = pd.DataFrame({
            "行番号": list(sample_values.index),
            "削除される列の値": self._series_to_list(sample_values),
            "状態": ["列削除"] * len(sample_values),
        })
        return preview_df

    # ========== Execute Methods ==========

    def _execute_trim(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        self.df[col] = self.df[col].astype(str).str.strip()
        return self.df

    def _execute_trim_fullwidth(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        self.df[col] = self.df[col].astype(str).str.replace('\u3000', ' ', regex=False).str.strip()
        return self.df

    def _execute_remove_invisible(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        # タブ、改行、ゼロ幅スペースなどを除去
        self.df[col] = self.df[col].astype(str).str.replace(r'[\t\n\r\x0b\x0c\u200b\u200c\u200d\ufeff]', '', regex=True)
        self.df[col] = self.df[col].str.strip()
        return self.df

    def _execute_mask_pii(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        pii_types = params.get("pii_types", [])

        for pii_type in pii_types:
            self.df = self._execute_mask_pii_type({"column": col, "pii_type": pii_type})
        return self.df

    def _execute_mask_pii_type(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        pii_type = params["pii_type"]

        # マスク用パターン（検出パターンと同じ厳密なものを使用）
        patterns = {
            # 日本の電話番号: 090/080/070で始まるか、市外局番形式
            "PHONE": (r'0[789]0-?\d{4}-?\d{4}|0\d{1,4}-\d{1,4}-\d{4}', '***-****-****'),
            "EMAIL": (r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', '***@***.***'),
            # クレジットカード: 16桁（ハイフン区切り必須またはスペース区切り）
            "CREDIT_CARD": (r'\d{4}[-\s]\d{4}[-\s]\d{4}[-\s]\d{4}', '****-****-****-****'),
            # マイナンバー: 12桁連続
            "ID_NUMBER": (r'(?<!\d)\d{12}(?!\d)', '************'),
        }

        if pii_type in patterns:
            pattern, replacement = patterns[pii_type]
            self.df[col] = self.df[col].astype(str).str.replace(pattern, replacement, regex=True)
        return self.df

    def _execute_apply_mapping(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        mappings = params.get("mappings", {})
        self.df[col] = self.df[col].replace(mappings)
        return self.df

    def _execute_standardize_date(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        target_format = params.get("target_format", "%Y-%m-%d")

        def parse_date(val):
            """様々な日付フォーマットをパース"""
            if pd.isna(val):
                return pd.NaT
            val_str = str(val).strip()
            if val_str in ["", "nan", "None", "NaT"]:
                return pd.NaT

            # 日本語形式の処理
            if "年" in val_str and "月" in val_str:
                val_str = val_str.replace("年", "-").replace("月", "-").replace("日", "")

            # 様々なフォーマットを試行
            formats_to_try = [
                "%Y-%m-%d",      # ISO
                "%Y/%m/%d",      # Japan/Asia
                "%d/%m/%Y",      # EU
                "%m/%d/%Y",      # US
                "%d-%m-%Y",      # EU with dash
                "%d.%m.%Y",      # EU with dot
                "%Y%m%d",        # Compact
                "%b %d, %Y",     # Jan 15, 2024
                "%d %b %Y",      # 15 Jan 2024
                "%d-%b-%Y",      # 15-Jan-2024
                "%B %d, %Y",     # January 15, 2024
            ]

            for fmt in formats_to_try:
                try:
                    return pd.to_datetime(val_str, format=fmt)
                except (ValueError, TypeError):
                    continue

            # 最後にpandasの自動推論を試行
            try:
                return pd.to_datetime(val_str, dayfirst=True)
            except:
                return pd.NaT

        # パースして目標フォーマットに変換
        parsed = self.df[col].apply(parse_date)
        self.df[col] = parsed.dt.strftime(target_format)
        # NaTの場合はNoneに
        self.df[col] = self.df[col].replace("NaT", None)
        return self.df

    def _execute_convert_to_datetime(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        # dayfirst=Trueで欧州式(DD/MM)を優先
        self.df[col] = pd.to_datetime(self.df[col], errors='coerce', dayfirst=True)
        return self.df

    def _execute_nullify_invalid_dates(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        self.df[col] = pd.to_datetime(self.df[col], errors='coerce')
        return self.df

    def _execute_convert_to_numeric(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        self.df[col] = pd.to_numeric(self.df[col], errors='coerce')
        return self.df

    def _execute_replace_invalid_numeric(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        replacement = params.get("replacement", 0)
        numeric = pd.to_numeric(self.df[col], errors='coerce')
        self.df[col] = numeric.fillna(replacement)
        return self.df

    def _execute_filter_numeric(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        numeric = pd.to_numeric(self.df[col], errors='coerce')
        self.df = self.df[numeric.notna()].reset_index(drop=True)
        return self.df

    def _execute_fill_na(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        method = params.get("method")
        value = params.get("value")

        if method == "mean":
            fill_value = self.df[col].mean()
        elif method == "median":
            fill_value = self.df[col].median()
        elif method == "mode":
            fill_value = self.df[col].mode().iloc[0] if len(self.df[col].mode()) > 0 else None
        else:
            fill_value = value

        if fill_value is not None:
            self.df[col] = self.df[col].fillna(fill_value)
        return self.df

    def _execute_drop_na(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        self.df = self.df.dropna(subset=[col]).reset_index(drop=True)
        return self.df

    def _execute_drop_column(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        self.df = self.df.drop(columns=[col])
        return self.df

    def _execute_clip(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        min_val = params.get("min")
        max_val = params.get("max")
        self.df[col] = self.df[col].clip(lower=min_val, upper=max_val)
        return self.df

    def _execute_nullify_outliers(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        min_val = params.get("min")
        max_val = params.get("max")

        mask = pd.Series([True] * len(self.df))
        if min_val is not None:
            mask &= self.df[col] >= min_val
        if max_val is not None:
            mask &= self.df[col] <= max_val

        self.df.loc[~mask, col] = np.nan
        return self.df

    def _execute_filter_range(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        min_val = params.get("min")
        max_val = params.get("max")

        mask = pd.Series([True] * len(self.df))
        if min_val is not None:
            mask &= self.df[col] >= min_val
        if max_val is not None:
            mask &= self.df[col] <= max_val

        self.df = self.df[mask].reset_index(drop=True)
        return self.df

    def _execute_filter_values(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        exclude_values = params.get("exclude_values", [])
        self.df = self.df[~self.df[col].isin(exclude_values)].reset_index(drop=True)
        return self.df

    def _execute_group_rare_values(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        threshold = params.get("threshold", 0.01)
        other_label = params.get("other_label", "その他")

        value_counts = self.df[col].value_counts(normalize=True)
        rare_values = value_counts[value_counts < threshold].index.tolist()
        self.df[col] = self.df[col].replace(rare_values, other_label)
        return self.df

    def _execute_keep_top_n(self, params: Dict) -> pd.DataFrame:
        col = params["column"]
        n = params.get("n", 20)
        other_label = params.get("other_label", "その他")

        top_values = self.df[col].value_counts().head(n).index.tolist()
        self.df[col] = self.df[col].apply(lambda x: x if x in top_values else other_label)
        return self.df
