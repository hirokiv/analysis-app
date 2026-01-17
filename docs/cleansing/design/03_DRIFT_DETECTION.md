# ドリフト検出 詳細設計書

## 概要

基準データ（Reference）と現在データ（Current）を比較し、データドリフト（分布変化）とラベリング異常を検出する機能の設計。

---

## 検出対象の異常タイプ

| タイプ | 説明 | 検出方法 |
|--------|------|----------|
| **新規ラベル** | 基準データに存在しない新しいカテゴリ値 | 集合差分 |
| **消失ラベル** | 基準データにあったが現在データにないカテゴリ値 | 集合差分 |
| **表記ゆれ** | 同義だが表記が異なるラベル（typo含む） | 類似度計算 |
| **分布変化** | ラベルは同じだが比率が大幅に変化 | PSI, カイ二乗検定 |

---

## 検出アルゴリズム詳細

### 1. ラベル変化検出

#### 1.1 新規ラベル検出

```python
def detect_new_labels(
    reference_values: set,
    current_values: set
) -> set:
    """基準データに存在しない新規ラベルを検出"""
    return current_values - reference_values
```

**サンプルデータでの期待結果:**
- `pref`: `{"Tokyo-to", "Hokkaido"}`
- `device`: `{"sp", "PC"}`

#### 1.2 消失ラベル検出

```python
def detect_missing_labels(
    reference_values: set,
    current_values: set
) -> set:
    """現在データに存在しない消失ラベルを検出"""
    return reference_values - current_values
```

**サンプルデータでの期待結果:**
- `pref`: `{"Tokyo"}`
- `device`: `{}`（消失なし）

---

### 2. 表記ゆれ検出

#### 2.1 類似度計算（Levenshtein距離）

```python
from difflib import SequenceMatcher

def find_similar_labels(
    new_labels: set,
    reference_values: set,
    threshold: float = 0.7
) -> list[tuple[str, str, float]]:
    """
    新規ラベルと基準ラベルの類似ペアを検出

    Returns:
        [(new_label, similar_ref_label, similarity_score), ...]
    """
    similar_pairs = []

    for new_label in new_labels:
        for ref_label in reference_values:
            ratio = SequenceMatcher(None, new_label, ref_label).ratio()
            if ratio >= threshold:
                similar_pairs.append((new_label, ref_label, ratio))

    return sorted(similar_pairs, key=lambda x: x[2], reverse=True)
```

**サンプルデータでの期待結果:**
- `("Tokyo-to", "Tokyo", 0.77)` → 表記ゆれの可能性
- `("sp", "...")` → 類似度低い（ドメイン知識が必要）

#### 2.2 音韻類似度（オプション）

日本語向けにはカタカナ変換後の比較も有効：
```python
import jaconv  # オプション

def normalize_for_comparison(text: str) -> str:
    """比較用に正規化"""
    text = text.lower()
    text = text.strip()
    # カタカナをひらがなに（日本語の場合）
    return text
```

---

### 3. 分布変化検出

#### 3.1 PSI (Population Stability Index)

**PSIの計算式:**
```
PSI = Σ (Current% - Reference%) × ln(Current% / Reference%)
```

**解釈:**
- PSI < 0.1: 変化なし
- 0.1 ≤ PSI < 0.25: 軽微な変化（Warning）
- PSI ≥ 0.25: 大幅な変化（Critical）

```python
import numpy as np

def calculate_psi(
    reference_dist: dict[str, float],
    current_dist: dict[str, float],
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

    return psi


def get_distribution(series: pd.Series) -> dict[str, float]:
    """Seriesから分布（比率）を計算"""
    counts = series.value_counts(normalize=True)
    return counts.to_dict()
```

**サンプルデータでの期待結果:**
- `plan` 列: PSI ≈ 1.2（Critical）
  - Free: 60% → 10%
  - Pro: 10% → 70%

#### 3.2 カイ二乗検定

```python
from scipy import stats

def chi_square_test(
    reference_counts: dict[str, int],
    current_counts: dict[str, int]
) -> tuple[float, float, bool]:
    """
    カイ二乗検定による分布変化の検定

    Returns:
        (chi2_statistic, p_value, is_significant)
    """
    all_labels = sorted(set(reference_counts.keys()) | set(current_counts.keys()))

    observed = [current_counts.get(label, 0) for label in all_labels]
    expected = [reference_counts.get(label, 0) for label in all_labels]

    # 期待度数を現在データの総数に合わせてスケーリング
    total_observed = sum(observed)
    total_expected = sum(expected)

    if total_expected == 0:
        return 0.0, 1.0, False

    expected_scaled = [e * total_observed / total_expected for e in expected]

    # ゼロを除外
    valid_pairs = [(o, e) for o, e in zip(observed, expected_scaled) if e > 0]
    if len(valid_pairs) < 2:
        return 0.0, 1.0, False

    observed_valid = [p[0] for p in valid_pairs]
    expected_valid = [p[1] for p in valid_pairs]

    chi2, p_value = stats.chisquare(observed_valid, expected_valid)

    return chi2, p_value, p_value < 0.05
```

---

## DriftDetector クラス設計

```python
# backend/cleansing/lib/drift.py

from dataclasses import dataclass
from typing import Optional
import pandas as pd
import numpy as np

@dataclass
class ColumnDriftReport:
    """列単位のドリフトレポート"""
    column: str
    dtype: str

    # ラベル変化
    new_labels: set
    missing_labels: set
    similar_pairs: list  # [(new, ref, score), ...]

    # 分布変化
    psi_score: Optional[float]
    chi2_statistic: Optional[float]
    chi2_pvalue: Optional[float]

    # 分布詳細
    reference_dist: dict
    current_dist: dict

    # 判定
    drift_detected: bool
    alert_level: str  # "info", "warning", "critical"
    alerts: list[str]


@dataclass
class DriftReport:
    """全体ドリフトレポート"""
    overall_score: float
    alert_level: str
    column_reports: dict[str, ColumnDriftReport]
    summary: dict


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
        columns: list[str] = None
    ) -> DriftReport:
        """
        全列のドリフト検出を実行

        Args:
            columns: 検出対象列（Noneなら全カテゴリ列）

        Returns:
            DriftReport
        """
        if columns is None:
            # カテゴリカル列を自動検出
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
        ref_values = set(ref_series.dropna().unique())
        cur_values = set(cur_series.dropna().unique())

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
        chi2, pvalue, _ = chi_square_test(ref_counts, cur_counts)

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

    def _get_categorical_columns(self) -> list[str]:
        """カテゴリカル列を取得"""
        common_cols = set(self.ref_df.columns) & set(self.cur_df.columns)
        categorical = []

        for col in common_cols:
            if self.cur_df[col].dtype == 'object' or self.cur_df[col].dtype.name == 'category':
                categorical.append(col)
            elif self.cur_df[col].nunique() < 20:  # 低カーディナリティの数値列も含む
                categorical.append(col)

        return categorical

    def _create_summary(self, column_reports: dict) -> dict:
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
```

---

## マッピング提案機能

検出結果からマッピング（置換ルール）を自動提案する機能。

```python
def suggest_mappings(
    drift_report: DriftReport
) -> dict[str, dict[str, str]]:
    """
    ドリフトレポートからマッピング提案を生成

    Returns:
        {column: {new_label: suggested_mapping}}
    """
    suggestions = {}

    for col, report in drift_report.column_reports.items():
        col_mappings = {}

        # 類似ペアからの提案
        for new_label, ref_label, score in report.similar_pairs:
            if score >= 0.8:  # 高い類似度のみ
                col_mappings[new_label] = ref_label

        # 消失ラベル + 新規ラベルの組み合わせ提案
        if len(report.missing_labels) == 1 and len(report.new_labels) == 1:
            missing = list(report.missing_labels)[0]
            new = list(report.new_labels)[0]
            if new not in col_mappings:
                col_mappings[new] = missing

        if col_mappings:
            suggestions[col] = col_mappings

    return suggestions
```

---

## Evidently AI 連携（オプション）

```python
from evidently.report import Report
from evidently.metric_preset import DataDriftPreset

def generate_evidently_report(
    reference_df: pd.DataFrame,
    current_df: pd.DataFrame
) -> str:
    """Evidently AIによるHTMLレポート生成"""
    report = Report(metrics=[DataDriftPreset()])
    report.run(
        reference_data=reference_df,
        current_data=current_df
    )

    # HTMLとして保存
    html_path = "/tmp/drift_report.html"
    report.save_html(html_path)

    return html_path
```

---

## DB保存形式

```python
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
```

---

## 次のドキュメント

→ [04_UI_COMPONENTS.md](04_UI_COMPONENTS.md) - UI設計
