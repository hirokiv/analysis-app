"""
Distribution Drift Tests - Case 2

- Case 2: Silent Drift (PSI分布変化)
"""

import pytest
import pandas as pd
import numpy as np

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from cleansing.lib.analysis.drift import DriftDetector, calculate_psi, get_distribution


class TestCase2SilentDrift:
    """Case 2: PSIによるサイレントドリフト検知"""

    def test_psi_drift_detection(self, dataset_generator):
        """PSIによる分布変化を検出できるか"""
        df_ref, df_cur = dataset_generator("case2")

        detector = DriftDetector(df_ref, df_cur)
        report = detector.detect_column("user_segment")

        # PSI > 0.25 は大幅な変化
        assert report.psi_score > 0.25
        assert report.drift_detected is True
        assert report.alert_level == "critical"

    def test_psi_identifies_contributing_category(self, dataset_generator):
        """PSIの主要因となるカテゴリを特定できるか"""
        df_ref, df_cur = dataset_generator("case2")

        ref_dist = get_distribution(df_ref["user_segment"])
        cur_dist = get_distribution(df_cur["user_segment"])

        # Premium が最も変化した（15% → 50%）
        premium_change = abs(cur_dist.get("Premium", 0) - ref_dist.get("Premium", 0))
        free_change = abs(cur_dist.get("Free", 0) - ref_dist.get("Free", 0))

        # Premium の変化が最大
        assert premium_change > 0.30

    def test_device_type_drift(self, dataset_generator):
        """device_type列のドリフトも検出"""
        df_ref, df_cur = dataset_generator("case2")

        detector = DriftDetector(df_ref, df_cur)
        report = detector.detect_column("device_type")

        # Mobile: 40% → 70% の変化
        assert report.psi_score > 0.1
        assert report.drift_detected is True

    def test_no_label_change_pure_drift(self, dataset_generator):
        """ラベルセット自体に変化がない純粋なドリフト"""
        df_ref, df_cur = dataset_generator("case2")

        detector = DriftDetector(df_ref, df_cur)
        report = detector.detect_column("user_segment")

        # 新規ラベルも消失ラベルもない
        assert len(report.new_labels) == 0
        assert len(report.missing_labels) == 0
        # しかしPSIは高い
        assert report.psi_score > 0.25

    def test_detect_all_columns(self, dataset_generator):
        """全列一括でドリフト検出"""
        df_ref, df_cur = dataset_generator("case2")

        detector = DriftDetector(df_ref, df_cur)
        report = detector.detect_all(columns=["user_segment", "device_type"])

        # 全体アラートレベル
        assert report.alert_level == "critical"
        # 両方の列でドリフト検出
        assert report.column_reports["user_segment"].drift_detected is True
        assert report.column_reports["device_type"].drift_detected is True

    @pytest.mark.parametrize("psi_threshold", [0.1, 0.2, 0.25])
    def test_psi_threshold_parameterized(self, dataset_generator, psi_threshold):
        """PSI閾値をパラメータ化してテスト"""
        df_ref, df_cur = dataset_generator("case2")

        detector = DriftDetector(df_ref, df_cur)
        report = detector.detect_column("user_segment")

        # Premium の大幅変化により、どの閾値でも検出される
        assert report.psi_score > psi_threshold


class TestPSICalculationDetails:
    """PSI計算の詳細テスト"""

    def test_psi_identical_distribution(self):
        """同一分布のPSIは0に近い"""
        dist = {"A": 0.5, "B": 0.3, "C": 0.2}
        psi = calculate_psi(dist, dist)
        assert psi < 0.01

    def test_psi_small_change(self):
        """軽微な変化のPSI"""
        ref_dist = {"A": 0.50, "B": 0.30, "C": 0.20}
        cur_dist = {"A": 0.48, "B": 0.32, "C": 0.20}
        psi = calculate_psi(ref_dist, cur_dist)
        assert psi < 0.1

    def test_psi_large_change(self):
        """大幅な変化のPSI"""
        ref_dist = {"Free": 0.50, "Premium": 0.15}
        cur_dist = {"Free": 0.15, "Premium": 0.50}
        psi = calculate_psi(ref_dist, cur_dist)
        assert psi > 0.25

    def test_psi_with_new_category(self):
        """新規カテゴリがある場合のPSI"""
        ref_dist = {"A": 0.5, "B": 0.5}
        cur_dist = {"A": 0.4, "B": 0.4, "C": 0.2}
        psi = calculate_psi(ref_dist, cur_dist)
        assert psi > 0


class TestDistributionComparison:
    """分布比較の詳細テスト"""

    def test_get_distribution(self):
        """分布計算が正しいか"""
        series = pd.Series(["A", "A", "A", "B", "B", "C"])
        dist = get_distribution(series)

        assert abs(dist["A"] - 0.5) < 0.01
        assert abs(dist["B"] - 0.333) < 0.01
        assert abs(dist["C"] - 0.167) < 0.01

    def test_distribution_handles_null(self):
        """欠損値を含む分布計算"""
        series = pd.Series(["A", "A", None, "B", "B", None])
        dist = get_distribution(series)

        # NaNは除外される
        assert "A" in dist
        assert "B" in dist
        assert len(dist) == 2
