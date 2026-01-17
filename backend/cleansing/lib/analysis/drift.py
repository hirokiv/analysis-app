"""
DriftDetector - ドリフト検出エンジン
"""

from dataclasses import dataclass, field
from typing import List, Optional, Set, Tuple, Dict
from difflib import SequenceMatcher
import pandas as pd
import numpy as np


@dataclass
class ColumnDriftReport:
    """列単位のドリフトレポート"""
    column: str
    dtype: str

    # ラベル変化
    new_labels: Set[str] = field(default_factory=set)
    missing_labels: Set[str] = field(default_factory=set)
    similar_pairs: List[Tuple[str, str, float]] = field(default_factory=list)

    # 分布変化
    psi_score: Optional[float] = None
    chi2_statistic: Optional[float] = None
    chi2_pvalue: Optional[float] = None

    # 分布詳細
    reference_dist: Dict[str, float] = field(default_factory=dict)
    current_dist: Dict[str, float] = field(default_factory=dict)

    # 判定
    drift_detected: bool = False
    alert_level: str = "info"  # "info", "warning", "critical"
    alerts: List[str] = field(default_factory=list)


@dataclass
class DriftReport:
    """全体ドリフトレポート"""
    overall_score: float = 0.0
    alert_level: str = "info"
    column_reports: Dict[str, ColumnDriftReport] = field(default_factory=dict)
    summary: Dict = field(default_factory=dict)


def detect_new_labels(reference_values: Set[str], current_values: Set[str]) -> Set[str]:
    """基準データに存在しない新規ラベルを検出"""
    return current_values - reference_values


def detect_missing_labels(reference_values: Set[str], current_values: Set[str]) -> Set[str]:
    """現在データに存在しない消失ラベルを検出"""
    return reference_values - current_values


def find_similar_labels(
    new_labels: Set[str],
    reference_values: Set[str],
    threshold: float = 0.7
) -> List[Tuple[str, str, float]]:
    """
    新規ラベルと基準ラベルの類似ペアを検出

    Returns:
        [(new_label, similar_ref_label, similarity_score), ...]
    """
    similar_pairs = []

    for new_label in new_labels:
        new_str = str(new_label)
        for ref_label in reference_values:
            ref_str = str(ref_label)
            ratio = SequenceMatcher(None, new_str.lower(), ref_str.lower()).ratio()
            if ratio >= threshold:
                similar_pairs.append((new_str, ref_str, ratio))

    return sorted(similar_pairs, key=lambda x: x[2], reverse=True)


def get_distribution(series: pd.Series) -> Dict[str, float]:
    """Seriesから分布（比率）を計算"""
    counts = series.value_counts(normalize=True)
    return {str(k): float(v) for k, v in counts.items()}


def calculate_psi(
    reference_dist: Dict[str, float],
    current_dist: Dict[str, float],
    epsilon: float = 0.0001
) -> float:
    """
    PSI（Population Stability Index）を計算

    Args:
        reference_dist: 基準分布 {label: ratio}
        current_dist: 現在分布 {label: ratio}
        epsilon: ゼロ除算防止用の微小値

    Returns:
        PSIスコア
    """
    all_labels = set(reference_dist.keys()) | set(current_dist.keys())

    psi = 0.0
    for label in all_labels:
        ref_pct = reference_dist.get(label, epsilon)
        cur_pct = current_dist.get(label, epsilon)

        # ゼロ対策
        ref_pct = max(ref_pct, epsilon)
        cur_pct = max(cur_pct, epsilon)

        psi += (cur_pct - ref_pct) * np.log(cur_pct / ref_pct)

    return float(psi)


def chi_square_test(
    reference_counts: Dict[str, int],
    current_counts: Dict[str, int]
) -> Tuple[float, float, bool]:
    """
    カイ二乗検定による分布変化の検定

    Returns:
        (chi2_statistic, p_value, is_significant)
    """
    try:
        from scipy import stats
    except ImportError:
        return 0.0, 1.0, False

    # 共通ラベルのみで検定（新規/消失ラベルは別途検出）
    common_labels = sorted(set(reference_counts.keys()) & set(current_counts.keys()))

    if len(common_labels) < 2:
        return 0.0, 1.0, False

    observed = [current_counts.get(label, 0) for label in common_labels]
    expected = [reference_counts.get(label, 0) for label in common_labels]

    total_observed = sum(observed)
    total_expected = sum(expected)

    if total_expected == 0 or total_observed == 0:
        return 0.0, 1.0, False

    # 期待度数を現在データの総数に合わせてスケーリング
    expected_scaled = [e * total_observed / total_expected for e in expected]

    # ゼロを除外
    valid_pairs = [(o, e) for o, e in zip(observed, expected_scaled) if e > 0]
    if len(valid_pairs) < 2:
        return 0.0, 1.0, False

    observed_valid = [p[0] for p in valid_pairs]
    expected_valid = [p[1] for p in valid_pairs]

    # 合計を一致させる（丸め誤差対策）
    sum_obs = sum(observed_valid)
    sum_exp = sum(expected_valid)
    if abs(sum_obs - sum_exp) > 1e-6:
        scale = sum_obs / sum_exp
        expected_valid = [e * scale for e in expected_valid]

    try:
        chi2, p_value = stats.chisquare(observed_valid, expected_valid)
        return float(chi2), float(p_value), p_value < 0.05
    except ValueError:
        return 0.0, 1.0, False


class DriftDetector:
    """ドリフト検出エンジン"""

    # 閾値設定
    PSI_WARNING = 0.1
    PSI_CRITICAL = 0.25
    SIMILARITY_THRESHOLD = 0.7

    def __init__(
        self,
        reference_df: pd.DataFrame,
        current_df: pd.DataFrame
    ):
        self.ref_df = reference_df
        self.cur_df = current_df

    def detect_all(
        self,
        columns: List[str] = None
    ) -> DriftReport:
        """
        全列のドリフト検出を実行

        Args:
            columns: 検出対象列（Noneなら全カテゴリ列）

        Returns:
            DriftReport
        """
        if columns is None:
            columns = self._get_categorical_columns()

        column_reports = {}
        total_score = 0.0
        max_alert_level = "info"

        for col in columns:
            if col in self.ref_df.columns and col in self.cur_df.columns:
                report = self.detect_column(col)
                column_reports[col] = report
                total_score += report.psi_score or 0

                if report.alert_level == "critical":
                    max_alert_level = "critical"
                elif report.alert_level == "warning" and max_alert_level != "critical":
                    max_alert_level = "warning"

        overall_score = total_score / len(columns) if columns else 0

        return DriftReport(
            overall_score=overall_score,
            alert_level=max_alert_level,
            column_reports=column_reports,
            summary=self._create_summary(column_reports)
        )

    def detect_column(self, column: str) -> ColumnDriftReport:
        """単一列のドリフト検出"""
        ref_series = self.ref_df[column]
        cur_series = self.cur_df[column]

        # ラベル検出
        ref_values = set(str(v) for v in ref_series.dropna().unique())
        cur_values = set(str(v) for v in cur_series.dropna().unique())

        new_labels = detect_new_labels(ref_values, cur_values)
        missing_labels = detect_missing_labels(ref_values, cur_values)
        similar_pairs = find_similar_labels(new_labels, ref_values, self.SIMILARITY_THRESHOLD)

        # 分布計算
        ref_dist = get_distribution(ref_series)
        cur_dist = get_distribution(cur_series)

        # PSI計算
        psi_score = calculate_psi(ref_dist, cur_dist)

        # カイ二乗検定
        ref_counts = ref_series.value_counts().to_dict()
        cur_counts = cur_series.value_counts().to_dict()
        ref_counts_str = {str(k): v for k, v in ref_counts.items()}
        cur_counts_str = {str(k): v for k, v in cur_counts.items()}
        chi2, pvalue, _ = chi_square_test(ref_counts_str, cur_counts_str)

        # アラート判定
        alerts = []
        alert_level = "info"

        if new_labels:
            alerts.append(f"新規ラベル検出: {new_labels}")
            alert_level = "warning"

        if missing_labels:
            alerts.append(f"消失ラベル: {missing_labels}")
            alert_level = "warning"

        if similar_pairs:
            pairs_str = ", ".join([f"{p[0]}≈{p[1]}" for p in similar_pairs[:3]])
            alerts.append(f"表記ゆれの可能性: {pairs_str}")

        if psi_score >= self.PSI_CRITICAL:
            alerts.append(f"大幅な分布変化 (PSI={psi_score:.3f})")
            alert_level = "critical"
        elif psi_score >= self.PSI_WARNING:
            alerts.append(f"分布変化検出 (PSI={psi_score:.3f})")
            if alert_level != "critical":
                alert_level = "warning"

        drift_detected = alert_level != "info"

        return ColumnDriftReport(
            column=column,
            dtype=str(cur_series.dtype),
            new_labels=new_labels,
            missing_labels=missing_labels,
            similar_pairs=similar_pairs,
            psi_score=psi_score,
            chi2_statistic=chi2,
            chi2_pvalue=pvalue,
            reference_dist=ref_dist,
            current_dist=cur_dist,
            drift_detected=drift_detected,
            alert_level=alert_level,
            alerts=alerts
        )

    def _get_categorical_columns(self) -> List[str]:
        """カテゴリカル列を取得"""
        common_cols = set(self.ref_df.columns) & set(self.cur_df.columns)
        categorical = []

        for col in common_cols:
            if self.cur_df[col].dtype == 'object' or self.cur_df[col].dtype.name == 'category':
                categorical.append(col)
            elif self.cur_df[col].nunique() < 20:
                categorical.append(col)

        return categorical

    def _create_summary(self, column_reports: Dict[str, ColumnDriftReport]) -> dict:
        """サマリー作成"""
        total_new = sum(len(r.new_labels) for r in column_reports.values())
        total_missing = sum(len(r.missing_labels) for r in column_reports.values())
        critical_cols = [c for c, r in column_reports.items() if r.alert_level == "critical"]
        warning_cols = [c for c, r in column_reports.items() if r.alert_level == "warning"]

        return {
            "columns_analyzed": len(column_reports),
            "columns_with_drift": len(critical_cols) + len(warning_cols),
            "total_new_labels": total_new,
            "total_missing_labels": total_missing,
            "critical_columns": critical_cols,
            "warning_columns": warning_cols
        }


def suggest_mappings(drift_report: DriftReport) -> Dict[str, Dict[str, str]]:
    """
    ドリフトレポートからマッピング提案を生成

    Returns:
        {column: {new_label: suggested_mapping}}
    """
    suggestions = {}

    for col, report in drift_report.column_reports.items():
        col_mappings = {}

        # 類似ペアからの提案（閾値を0.7に下げる）
        for new_label, ref_label, score in report.similar_pairs:
            if score >= 0.7:
                col_mappings[new_label] = ref_label

        # 消失ラベル + 新規ラベルの組み合わせ提案
        # 消失ラベルが1つで、新規ラベルに未マッピングのものがある場合
        if len(report.missing_labels) == 1:
            missing = list(report.missing_labels)[0]
            for new_label in report.new_labels:
                if new_label not in col_mappings:
                    # 類似度チェック
                    for nl, rl, score in report.similar_pairs:
                        if nl == new_label and rl == missing:
                            col_mappings[new_label] = missing
                            break

        if col_mappings:
            suggestions[col] = col_mappings

    return suggestions


def drift_report_to_db(report: DriftReport) -> dict:
    """DriftReportをDB保存形式に変換"""
    column_reports_json = {}
    for col, cr in report.column_reports.items():
        column_reports_json[col] = {
            "drift_detected": cr.drift_detected,
            "alert_level": cr.alert_level,
            "psi_score": cr.psi_score,
            "new_labels": list(cr.new_labels),
            "missing_labels": list(cr.missing_labels),
            "similar_pairs": cr.similar_pairs,
            "reference_dist": cr.reference_dist,
            "current_dist": cr.current_dist,
            "alerts": cr.alerts
        }

    new_labels_all = {}
    missing_labels_all = {}
    for col, cr in report.column_reports.items():
        if cr.new_labels:
            new_labels_all[col] = list(cr.new_labels)
        if cr.missing_labels:
            missing_labels_all[col] = list(cr.missing_labels)

    return {
        "overall_score": report.overall_score,
        "alert_level": report.alert_level,
        "column_reports": column_reports_json,
        "new_labels": new_labels_all,
        "missing_labels": missing_labels_all,
        "distribution_changes": {
            col: {"psi": cr.psi_score}
            for col, cr in report.column_reports.items()
            if cr.psi_score and cr.psi_score >= 0.1
        },
        "alerts": [
            {"column": col, "message": alert}
            for col, cr in report.column_reports.items()
            for alert in cr.alerts
        ]
    }
