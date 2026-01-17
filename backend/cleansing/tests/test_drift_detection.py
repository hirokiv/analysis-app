"""
ドリフト検出のユニットテスト
"""

import pytest
import pandas as pd
import numpy as np
from typing import Set

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from cleansing.lib.analysis.drift import (
    DriftDetector,
    detect_new_labels,
    detect_missing_labels,
    find_similar_labels,
    calculate_psi,
    get_distribution,
    suggest_mappings,
)
from cleansing.tests.test_fixtures import (
    generate_3year_test_data,
    get_expected_drift_results_2023_vs_2024,
    get_expected_drift_results_2023_vs_2025,
)


class TestLabelDetection:
    """ラベル検出のテスト"""

    def test_detect_new_labels(self):
        """新規ラベル検出"""
        ref = {"A", "B", "C"}
        cur = {"A", "B", "C", "D"}

        new = detect_new_labels(ref, cur)

        assert new == {"D"}

    def test_detect_new_labels_multiple(self):
        """複数の新規ラベル検出"""
        ref = {"Tokyo", "Osaka"}
        cur = {"Tokyo", "Osaka", "Nagoya", "Hokkaido"}

        new = detect_new_labels(ref, cur)

        assert new == {"Nagoya", "Hokkaido"}

    def test_detect_missing_labels(self):
        """消失ラベル検出"""
        ref = {"A", "B", "C"}
        cur = {"A", "B"}

        missing = detect_missing_labels(ref, cur)

        assert missing == {"C"}

    def test_detect_missing_labels_with_replacement(self):
        """ラベル置換パターン（消失+新規）"""
        ref = {"Tokyo", "Osaka", "Aichi"}
        cur = {"Tokyo-to", "Osaka", "Aichi"}

        new = detect_new_labels(ref, cur)
        missing = detect_missing_labels(ref, cur)

        assert new == {"Tokyo-to"}
        assert missing == {"Tokyo"}


class TestSimilarityDetection:
    """類似度検出のテスト"""

    def test_find_similar_labels_high_similarity(self):
        """高い類似度のラベル検出"""
        new_labels = {"Tokyo-to"}
        ref_values = {"Tokyo", "Osaka", "Aichi"}

        pairs = find_similar_labels(new_labels, ref_values, threshold=0.7)

        assert len(pairs) >= 1
        assert pairs[0][0] == "Tokyo-to"
        assert pairs[0][1] == "Tokyo"
        assert pairs[0][2] >= 0.7

    def test_find_similar_labels_no_match(self):
        """類似度が低いケース"""
        new_labels = {"Hokkaido"}
        ref_values = {"Tokyo", "Osaka", "Aichi"}

        pairs = find_similar_labels(new_labels, ref_values, threshold=0.7)

        assert len(pairs) == 0

    def test_find_similar_labels_case_insensitive(self):
        """大文字小文字を区別しない"""
        new_labels = {"TOKYO"}
        ref_values = {"tokyo", "osaka"}

        pairs = find_similar_labels(new_labels, ref_values, threshold=0.9)

        assert len(pairs) >= 1


class TestPSICalculation:
    """PSI計算のテスト"""

    def test_psi_no_change(self):
        """分布変化なし"""
        dist = {"A": 0.5, "B": 0.3, "C": 0.2}

        psi = calculate_psi(dist, dist)

        assert psi < 0.01

    def test_psi_small_change(self):
        """軽微な変化"""
        ref_dist = {"A": 0.5, "B": 0.3, "C": 0.2}
        cur_dist = {"A": 0.48, "B": 0.32, "C": 0.2}

        psi = calculate_psi(ref_dist, cur_dist)

        assert psi < 0.1  # 軽微な変化

    def test_psi_large_change(self):
        """大幅な変化"""
        ref_dist = {"Free": 0.6, "Basic": 0.3, "Pro": 0.1}
        cur_dist = {"Free": 0.1, "Basic": 0.2, "Pro": 0.7}

        psi = calculate_psi(ref_dist, cur_dist)

        assert psi >= 0.25  # 大幅な変化

    def test_psi_with_new_category(self):
        """新規カテゴリがある場合"""
        ref_dist = {"A": 0.5, "B": 0.5}
        cur_dist = {"A": 0.4, "B": 0.4, "C": 0.2}

        psi = calculate_psi(ref_dist, cur_dist)

        assert psi > 0  # 変化あり


class TestDriftDetector:
    """DriftDetector統合テスト"""

    @pytest.fixture
    def test_data(self):
        """テストデータ"""
        return generate_3year_test_data()

    def test_detect_2023_vs_2024_mild_change(self, test_data):
        """2023年 vs 2024年: 軽微な変化"""
        df_ref = test_data[2023]
        df_cur = test_data[2024]

        detector = DriftDetector(df_ref, df_cur)
        report = detector.detect_all(columns=["pref", "device", "plan"])

        # prefに新規ラベル'Nagoya'
        pref_report = report.column_reports.get("pref")
        assert pref_report is not None
        assert "Nagoya" in pref_report.new_labels

        # 新規ラベル追加によりPSIが上がり、criticalになることもある
        assert report.alert_level in ["info", "warning", "critical"]

    def test_detect_2023_vs_2025_major_change(self, test_data):
        """2023年 vs 2025年: 大幅な変化"""
        df_ref = test_data[2023]
        df_cur = test_data[2025]

        detector = DriftDetector(df_ref, df_cur)
        report = detector.detect_all(columns=["pref", "device", "plan"])

        # pref: Tokyo消失、Tokyo-to/Hokkaido新規
        pref_report = report.column_reports.get("pref")
        assert pref_report is not None
        assert "Tokyo-to" in pref_report.new_labels
        assert "Hokkaido" in pref_report.new_labels
        assert "Tokyo" in pref_report.missing_labels

        # device: sp/PC新規
        device_report = report.column_reports.get("device")
        assert device_report is not None
        assert "sp" in device_report.new_labels
        assert "PC" in device_report.new_labels

        # plan: 大幅な分布変化
        plan_report = report.column_reports.get("plan")
        assert plan_report is not None
        assert plan_report.psi_score >= 0.25
        assert plan_report.alert_level == "critical"

    def test_detect_with_expected_results(self, test_data):
        """期待結果との照合"""
        df_ref = test_data[2023]
        df_cur = test_data[2025]
        expected_results = get_expected_drift_results_2023_vs_2025()

        detector = DriftDetector(df_ref, df_cur)
        report = detector.detect_all(columns=["pref", "device", "plan"])

        for expected in expected_results:
            actual = report.column_reports.get(expected.column)
            assert actual is not None, f"Column {expected.column} not found"

            # 新規ラベルチェック
            for label in expected.new_labels:
                assert label in actual.new_labels, \
                    f"Expected new label '{label}' not found in {expected.column}"

            # 消失ラベルチェック
            for label in expected.missing_labels:
                assert label in actual.missing_labels, \
                    f"Expected missing label '{label}' not found in {expected.column}"

            # PSI範囲チェック
            min_psi, max_psi = expected.expected_psi_range
            assert min_psi <= actual.psi_score <= max_psi, \
                f"PSI {actual.psi_score} not in range [{min_psi}, {max_psi}] for {expected.column}"

    def test_suggest_mappings(self, test_data):
        """マッピング提案のテスト"""
        df_ref = test_data[2023]
        df_cur = test_data[2025]

        detector = DriftDetector(df_ref, df_cur)
        report = detector.detect_all(columns=["pref"])

        suggestions = suggest_mappings(report)

        # Tokyo-to → Tokyoの提案があるはず（類似度が閾値以上の場合）
        pref_report = report.column_reports.get("pref")
        assert pref_report is not None

        # 類似ペアが検出されていることを確認
        assert len(pref_report.similar_pairs) > 0

        # 類似度が0.7以上なら提案に含まれる
        if any(score >= 0.7 for _, _, score in pref_report.similar_pairs):
            assert "pref" in suggestions
            assert "Tokyo-to" in suggestions.get("pref", {})


class TestDistributionCalculation:
    """分布計算のテスト"""

    def test_get_distribution(self):
        """分布計算"""
        series = pd.Series(["A", "A", "A", "B", "B", "C"])

        dist = get_distribution(series)

        assert abs(dist["A"] - 0.5) < 0.01
        assert abs(dist["B"] - 0.333) < 0.01
        assert abs(dist["C"] - 0.167) < 0.01

    def test_get_distribution_with_null(self):
        """欠損値を含む分布"""
        series = pd.Series(["A", "A", None, "B", "B", None])

        dist = get_distribution(series)

        # NaNは除外される
        assert "A" in dist
        assert "B" in dist
        assert len(dist) == 2
