"""
Schema Drift Tests - Cases 1, 3, 4

- Case 1: Label Chaos (新規ラベル・表記ゆれ)
- Case 3: Cardinality Explosion (カーディナリティ爆発)
- Case 4: Type/Null Corruption (型・欠損値異常)
"""

import pytest
import pandas as pd
import numpy as np

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from cleansing.lib.analysis.schema import SchemaDetector


class TestCase1LabelChaos:
    """Case 1: 新規ラベル・表記ゆれの検出"""

    @pytest.fixture
    def detector(self):
        return SchemaDetector()

    def test_new_label_detection(self, detector, dataset_generator):
        """未知のラベルを検出できるか"""
        df_ref, df_cur = dataset_generator("case1")

        report = detector.check_labels(df_ref, df_cur, column="category")

        assert report.status in ["WARNING", "ERROR"]
        assert "Unknown" in report.new_labels
        assert "Other" in report.new_labels

    def test_typo_label_detection(self, detector, dataset_generator):
        """表記ゆれ（略語）を検出できるか"""
        df_ref, df_cur = dataset_generator("case1")

        report = detector.check_labels(df_ref, df_cur, column="category")

        # "Elec" は "Electronics" の表記ゆれ
        assert "Elec" in report.new_labels

    def test_case_insensitive_fuzzy_match(self, detector, dataset_generator):
        """大文字小文字の揺れをFuzzy matchで検出できるか"""
        df_ref, df_cur = dataset_generator("case1")

        report = detector.check_labels(df_ref, df_cur, column="category")

        # Fuzzy matchの提案があるか
        assert len(report.fuzzy_proposals) > 0
        # "Elec" → "Electronics" の提案
        elec_proposals = [p for p in report.fuzzy_proposals if p["original"] == "Elec"]
        assert len(elec_proposals) > 0
        assert elec_proposals[0]["suggested"] == "Electronics"

    def test_region_label_chaos(self, detector, dataset_generator):
        """地域名の表記ゆれも検出できるか"""
        df_ref, df_cur = dataset_generator("case1")

        report = detector.check_labels(df_ref, df_cur, column="region")

        # 新規ラベル "Sapporo" と、表記ゆれ "tokyo", "TOKYO"
        assert report.status in ["WARNING", "ERROR"]
        assert "Sapporo" in report.new_labels
        # tokyo/TOKYO は Tokyo の表記ゆれとして検出
        case_variants = {"tokyo", "TOKYO"} & set(report.new_labels)
        assert len(case_variants) > 0


class TestCase3CardinalityExplosion:
    """Case 3: カーディナリティ爆発の検出"""

    @pytest.fixture
    def detector(self):
        return SchemaDetector()

    def test_cardinality_explosion_detection(self, detector, dataset_generator):
        """カーディナリティ爆発を検出できるか"""
        df_ref, df_cur = dataset_generator("case3")

        report = detector.check_cardinality(
            df_ref, df_cur, column="location", threshold=50
        )

        assert report.is_high_cardinality is True
        assert report.current_unique_count > 50
        assert report.reference_unique_count <= 10

    def test_cardinality_explosion_product_code(self, detector, dataset_generator):
        """product_codeのカーディナリティ爆発を検出"""
        df_ref, df_cur = dataset_generator("case3")

        report = detector.check_cardinality(
            df_ref, df_cur, column="product_code", threshold=100
        )

        assert report.is_high_cardinality is True
        # 500種類に爆発
        assert report.current_unique_count > 100

    def test_cardinality_recommendation(self, detector, dataset_generator):
        """カーディナリティ爆発時の推奨アクションがあるか"""
        df_ref, df_cur = dataset_generator("case3")

        report = detector.check_cardinality(
            df_ref, df_cur, column="location", threshold=50
        )

        # 推奨アクションが含まれる
        assert report.recommendation in ["SHOW_TOP_N_ONLY", "REQUIRE_REVIEW", "WARN"]

    def test_normal_cardinality_no_alert(self, detector, dataset_generator):
        """正常なカーディナリティではアラートが出ないか"""
        df_ref, df_cur = dataset_generator("case3")

        # 基準データ同士を比較（爆発なし）
        report = detector.check_cardinality(
            df_ref, df_ref, column="location", threshold=50
        )

        assert report.is_high_cardinality is False


class TestCase4TypeNullCorruption:
    """Case 4: 型・欠損値異常の検出"""

    @pytest.fixture
    def detector(self):
        return SchemaDetector()

    def test_type_mismatch_detection(self, detector, dataset_generator):
        """型の不一致を検出できるか"""
        df_ref, df_cur = dataset_generator("case4")

        report = detector.check_type_consistency(df_ref, df_cur, column="price")

        assert report.has_type_error is True
        assert report.error_type == "TYPE_MISMATCH"
        # 文字列が混入していることを検出
        assert len(report.invalid_values) > 0
        assert any(v in report.invalid_values for v in ["N/A", "TBD", "-", "null", ""])

    def test_null_spike_detection(self, detector, dataset_generator):
        """NULL率の急増を検出できるか"""
        df_ref, df_cur = dataset_generator("case4")

        report = detector.check_null_rate(
            df_ref, df_cur, column="quantity", threshold=0.10
        )

        assert report.has_null_spike == True
        # 基準: 約0%, 現行: 約30%
        assert report.current_null_rate > 0.25
        assert report.reference_null_rate < 0.05

    def test_score_column_no_error(self, detector, dataset_generator):
        """正常な列ではエラーが出ないか"""
        df_ref, df_cur = dataset_generator("case4")

        # score列は正常
        type_report = detector.check_type_consistency(df_ref, df_cur, column="score")
        null_report = detector.check_null_rate(df_ref, df_cur, column="score", threshold=0.10)

        assert type_report.has_type_error == False
        assert null_report.has_null_spike == False

    def test_detect_all_type_issues(self, detector, dataset_generator):
        """全列の型問題を一括検出"""
        df_ref, df_cur = dataset_generator("case4")

        reports = detector.check_all_types(df_ref, df_cur)

        # price列で型エラー
        assert "price" in reports
        assert reports["price"].has_type_error is True

        # quantity列でNULLスパイク
        assert "quantity" in reports
        assert reports["quantity"].has_null_spike is True
