"""
SchemaDetector - スキーマ・構造変化の検出

Cases:
- Case 1: Label Chaos (新規ラベル・表記ゆれ)
- Case 3: Cardinality Explosion (カーディナリティ爆発)
- Case 4: Type/Null Corruption (型・欠損値異常)
"""

from dataclasses import dataclass, field
from typing import List, Dict, Set, Optional, Any
from difflib import SequenceMatcher
import pandas as pd
import numpy as np


@dataclass
class LabelCheckReport:
    """ラベルチェックレポート"""
    column: str
    status: str = "OK"  # OK, WARNING, ERROR
    new_labels: Set[str] = field(default_factory=set)
    missing_labels: Set[str] = field(default_factory=set)
    fuzzy_proposals: List[Dict[str, Any]] = field(default_factory=list)
    reference_labels: Set[str] = field(default_factory=set)
    current_labels: Set[str] = field(default_factory=set)


@dataclass
class CardinalityReport:
    """カーディナリティチェックレポート"""
    column: str
    is_high_cardinality: bool = False
    reference_unique_count: int = 0
    current_unique_count: int = 0
    threshold: int = 50
    recommendation: str = "OK"  # OK, WARN, SHOW_TOP_N_ONLY, REQUIRE_REVIEW
    top_values: List[str] = field(default_factory=list)


@dataclass
class TypeCheckReport:
    """型チェックレポート"""
    column: str
    has_type_error: bool = False
    error_type: Optional[str] = None  # TYPE_MISMATCH, NULL_SPIKE, etc.
    reference_dtype: str = ""
    current_dtype: str = ""
    invalid_values: List[Any] = field(default_factory=list)
    invalid_count: int = 0
    # NULL関連
    has_null_spike: bool = False
    reference_null_rate: float = 0.0
    current_null_rate: float = 0.0


class SchemaDetector:
    """スキーマ変化検出エンジン"""

    SIMILARITY_THRESHOLD = 0.5  # Lower threshold to catch abbreviations like "Elec"

    def check_labels(
        self,
        df_ref: pd.DataFrame,
        df_cur: pd.DataFrame,
        column: str
    ) -> LabelCheckReport:
        """
        ラベル変化を検出（Case 1）

        - 新規ラベル検出
        - 消失ラベル検出
        - Fuzzy matchによる表記ゆれ提案
        """
        ref_labels = set(str(v) for v in df_ref[column].dropna().unique())
        cur_labels = set(str(v) for v in df_cur[column].dropna().unique())

        new_labels = cur_labels - ref_labels
        missing_labels = ref_labels - cur_labels

        # Fuzzy matchで表記ゆれを検出
        fuzzy_proposals = []
        for new_label in new_labels:
            best_match = None
            best_score = 0.0

            for ref_label in ref_labels:
                # 大文字小文字を無視して比較
                score = SequenceMatcher(
                    None,
                    new_label.lower(),
                    ref_label.lower()
                ).ratio()

                if score > best_score and score >= self.SIMILARITY_THRESHOLD:
                    best_score = score
                    best_match = ref_label

            if best_match:
                fuzzy_proposals.append({
                    "original": new_label,
                    "suggested": best_match,
                    "similarity": best_score
                })

        # ステータス判定
        status = "OK"
        if new_labels or missing_labels:
            status = "WARNING"
        if len(new_labels) > 5 or len(missing_labels) > 3:
            status = "ERROR"

        return LabelCheckReport(
            column=column,
            status=status,
            new_labels=new_labels,
            missing_labels=missing_labels,
            fuzzy_proposals=fuzzy_proposals,
            reference_labels=ref_labels,
            current_labels=cur_labels
        )

    def check_cardinality(
        self,
        df_ref: pd.DataFrame,
        df_cur: pd.DataFrame,
        column: str,
        threshold: int = 50
    ) -> CardinalityReport:
        """
        カーディナリティ爆発を検出（Case 3）
        """
        ref_unique = df_ref[column].nunique()
        cur_unique = df_cur[column].nunique()

        is_high_cardinality = cur_unique > threshold
        # 相対的な爆発も検出（10倍以上の増加）
        if ref_unique > 0 and cur_unique / ref_unique > 10:
            is_high_cardinality = True

        # 推奨アクション
        recommendation = "OK"
        if is_high_cardinality:
            if cur_unique > threshold * 5:
                recommendation = "REQUIRE_REVIEW"
            elif cur_unique > threshold * 2:
                recommendation = "SHOW_TOP_N_ONLY"
            else:
                recommendation = "WARN"

        # Top N 値
        top_values = df_cur[column].value_counts().head(10).index.tolist()

        return CardinalityReport(
            column=column,
            is_high_cardinality=is_high_cardinality,
            reference_unique_count=ref_unique,
            current_unique_count=cur_unique,
            threshold=threshold,
            recommendation=recommendation,
            top_values=[str(v) for v in top_values]
        )

    def check_type_consistency(
        self,
        df_ref: pd.DataFrame,
        df_cur: pd.DataFrame,
        column: str
    ) -> TypeCheckReport:
        """
        型の一貫性をチェック（Case 4）
        """
        ref_dtype = str(df_ref[column].dtype)
        cur_dtype = str(df_cur[column].dtype)

        report = TypeCheckReport(
            column=column,
            reference_dtype=ref_dtype,
            current_dtype=cur_dtype
        )

        # 基準が数値で、現在がobjectの場合は型エラーの可能性
        ref_is_numeric = pd.api.types.is_numeric_dtype(df_ref[column])

        if ref_is_numeric:
            # 現在データで数値変換を試みる
            if df_cur[column].dtype == object:
                invalid_values = []
                for val in df_cur[column].unique():
                    if pd.isna(val):
                        continue
                    try:
                        float(val)
                    except (ValueError, TypeError):
                        invalid_values.append(val)

                if invalid_values:
                    report.has_type_error = True
                    report.error_type = "TYPE_MISMATCH"
                    report.invalid_values = invalid_values
                    report.invalid_count = sum(
                        df_cur[column].isin(invalid_values)
                    )

        return report

    def check_null_rate(
        self,
        df_ref: pd.DataFrame,
        df_cur: pd.DataFrame,
        column: str,
        threshold: float = 0.10
    ) -> TypeCheckReport:
        """
        NULL率の急増をチェック（Case 4）
        """
        ref_null_rate = df_ref[column].isna().mean()
        cur_null_rate = df_cur[column].isna().mean()

        has_null_spike = (cur_null_rate - ref_null_rate) > threshold

        return TypeCheckReport(
            column=column,
            has_null_spike=has_null_spike,
            reference_null_rate=ref_null_rate,
            current_null_rate=cur_null_rate,
            reference_dtype=str(df_ref[column].dtype),
            current_dtype=str(df_cur[column].dtype)
        )

    def check_all_types(
        self,
        df_ref: pd.DataFrame,
        df_cur: pd.DataFrame,
        null_threshold: float = 0.10
    ) -> Dict[str, TypeCheckReport]:
        """
        全列の型チェック
        """
        common_columns = set(df_ref.columns) & set(df_cur.columns)
        reports = {}

        for col in common_columns:
            # 型チェック
            type_report = self.check_type_consistency(df_ref, df_cur, col)

            # NULLチェック
            null_report = self.check_null_rate(df_ref, df_cur, col, null_threshold)

            # マージ
            if null_report.has_null_spike:
                type_report.has_null_spike = True
                type_report.reference_null_rate = null_report.reference_null_rate
                type_report.current_null_rate = null_report.current_null_rate

            reports[col] = type_report

        return reports
