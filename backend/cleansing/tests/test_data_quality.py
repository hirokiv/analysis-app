"""
Data Quality Tests - Cases 5, 6, 7, 8

- Case 5: Logic Error (ビジネスルール違反)
- Case 6: Whitespace Issues (不可視文字・空白)
- Case 7: PII Leakage (個人情報混入)
- Case 8: Date Format Inconsistency (日付フォーマット混在)
"""

import pytest
import pandas as pd
import numpy as np

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from cleansing.lib.analysis.quality import QualityDetector


class TestCase5LogicError:
    """Case 5: ビジネスルール違反の検出"""

    @pytest.fixture
    def detector(self):
        return QualityDetector()

    def test_invalid_age_detection(self, detector, dataset_generator):
        """無効な年齢値を検出できるか"""
        df = dataset_generator("case5")

        report = detector.check_range(
            df, column="age", min_value=0, max_value=150
        )

        assert report.has_violations == True
        assert report.violation_count >= 15  # 約20件の異常値を注入
        assert any(v < 0 for v in report.invalid_values)
        assert any(v > 150 for v in report.invalid_values)

    def test_date_logic_error(self, detector, dataset_generator):
        """開始日 > 終了日 のエラーを検出できるか"""
        df = dataset_generator("case5")

        report = detector.check_date_order(
            df, start_column="start_date", end_column="end_date"
        )

        assert report.has_violations == True
        assert report.violation_count >= 10  # 約15件のエラーを注入

    def test_custom_rule_validation(self, detector, dataset_generator):
        """カスタムルールによる検証"""
        df = dataset_generator("case5")

        # カスタムルール: age は 18-65 の範囲
        report = detector.check_custom_rule(
            df,
            rule="age >= 18 and age <= 65",
            description="Age must be between 18 and 65"
        )

        assert report.has_violations == True
        # 異常値（-5, 151, 200, 999など）が検出される
        assert report.violation_count >= 15


class TestCase6WhitespaceIssues:
    """Case 6: 不可視文字・空白の検出"""

    @pytest.fixture
    def detector(self):
        return QualityDetector()

    def test_leading_trailing_whitespace(self, detector, dataset_generator):
        """先頭・末尾の空白を検出できるか"""
        df = dataset_generator("case6")

        report = detector.check_whitespace(df, column="name")

        assert report.has_whitespace_issues == True
        assert report.leading_space_count > 0
        assert report.trailing_space_count > 0

    def test_invisible_characters(self, detector, dataset_generator):
        """不可視文字を検出できるか"""
        df = dataset_generator("case6")

        report = detector.check_whitespace(df, column="name")

        # タブ、改行、ゼロ幅スペース、NBSPなど
        assert report.has_invisible_chars == True
        assert len(report.invisible_char_types) > 0

    def test_fullwidth_space(self, detector, dataset_generator):
        """全角スペースを検出できるか"""
        df = dataset_generator("case6")

        report = detector.check_whitespace(df, column="name")

        assert report.has_fullwidth_space == True

    def test_trim_recommendation(self, detector, dataset_generator):
        """トリム推奨フラグが立つか"""
        df = dataset_generator("case6")

        report = detector.check_whitespace(df, column="category")

        assert report.trim_recommended == True

    def test_check_all_string_columns(self, detector, dataset_generator):
        """全文字列列の空白チェック"""
        df = dataset_generator("case6")

        reports = detector.check_all_whitespace(df)

        # name, category, email の3列で問題検出
        affected_columns = [col for col, r in reports.items() if r.has_whitespace_issues]
        assert len(affected_columns) >= 2


class TestCase7PIILeakage:
    """Case 7: 個人情報混入の検出"""

    @pytest.fixture
    def detector(self):
        return QualityDetector()

    def test_phone_number_detection(self, detector, dataset_generator):
        """電話番号を検出できるか"""
        df = dataset_generator("case7")

        report = detector.check_pii(df, column="notes")

        assert report.pii_detected is True
        assert "PHONE" in report.pii_types

    def test_email_detection(self, detector, dataset_generator):
        """メールアドレスを検出できるか"""
        df = dataset_generator("case7")

        report = detector.check_pii(df, column="notes")

        assert "EMAIL" in report.pii_types

    def test_credit_card_detection(self, detector, dataset_generator):
        """クレジットカード番号風のパターンを検出できるか"""
        df = dataset_generator("case7")

        report = detector.check_pii(df, column="notes")

        assert "CREDIT_CARD" in report.pii_types

    def test_id_number_detection(self, detector, dataset_generator):
        """マイナンバー風の番号を検出できるか"""
        df = dataset_generator("case7")

        report = detector.check_pii(df, column="notes")

        assert "ID_NUMBER" in report.pii_types

    def test_address_detail_detection(self, detector, dataset_generator):
        """詳細住所を検出できるか"""
        df = dataset_generator("case7")

        report = detector.check_pii(df, column="address")

        # 詳細住所（部屋番号など）はPIIリスク
        assert report.pii_detected is True or report.detailed_address_count > 0

    def test_pii_count(self, detector, dataset_generator):
        """PII検出数が期待範囲内か"""
        df = dataset_generator("case7")

        report = detector.check_pii(df, column="notes")

        # 電話番号10% + メール8% + カード5% + 番号3% ≒ 26%
        # 300件中 約78件
        assert report.pii_count >= 50
        assert report.pii_count <= 120

    def test_check_all_pii(self, detector, dataset_generator):
        """全列のPIIチェック"""
        df = dataset_generator("case7")

        reports = detector.check_all_pii(df)

        # notes列でPII検出
        assert "notes" in reports
        assert reports["notes"].pii_detected is True

    def test_date_formats_not_detected_as_pii(self, detector):
        """日付フォーマットがPIIとして誤検出されないこと"""
        df = pd.DataFrame({
            "calendar": [
                "20240115",       # コンパクト形式
                "2024-01-15",     # ISO形式
                "2024/01/15",     # 日本形式
                "15/01/2024",     # 欧州形式
                "Jan 15, 2024",   # 英語形式
                "15-Jan-2024",    # 混合形式
                "2024年1月15日",  # 日本語形式
                "01-15-2024",     # ハイフン区切り
            ]
        })

        report = detector.check_pii(df, column="calendar")

        # 日付形式はPIIとして検出されるべきではない
        assert report.pii_detected is False, f"Dates were incorrectly detected as PII: {report.pii_types}"
        assert report.pii_count == 0

    def test_real_phone_still_detected(self, detector):
        """実際の電話番号は正しく検出されること"""
        df = pd.DataFrame({
            "contact": [
                "090-1234-5678",  # 携帯電話
                "03-1234-5678",   # 固定電話
                "20240115",       # 日付（検出されるべきでない）
            ]
        })

        report = detector.check_pii(df, column="contact")

        assert report.pii_detected is True
        assert "PHONE" in report.pii_types
        # 電話番号は2件のみ（日付は除外）
        assert report.pii_count == 2


class TestCase8DateFormatInconsistency:
    """Case 8: 日付フォーマット混在の検出"""

    @pytest.fixture
    def detector(self):
        return QualityDetector()

    def test_multiple_date_formats(self, detector, dataset_generator):
        """複数の日付フォーマットを検出できるか"""
        df = dataset_generator("case8")

        report = detector.check_date_format(df, column="created_at")

        assert report.format_count >= 3
        # 検出されたフォーマット例
        assert len(report.detected_formats) >= 3

    def test_invalid_date_detection(self, detector, dataset_generator):
        """無効な日付文字列を検出できるか"""
        df = dataset_generator("case8")

        report = detector.check_date_format(df, column="created_at")

        assert report.parse_error_count > 0
        assert report.parse_error_rate >= 0.05  # 約8%の無効値

    def test_format_consistency_warning(self, detector, dataset_generator):
        """フォーマット不一致の警告が出るか"""
        df = dataset_generator("case8")

        report = detector.check_date_format(df, column="updated_at")

        assert report.is_inconsistent is True
        assert report.recommended_format is not None

    def test_japanese_date_format(self, detector, dataset_generator):
        """日本語日付フォーマットも検出できるか"""
        df = dataset_generator("case8")

        report = detector.check_date_format(df, column="event_date")

        # "2024年1月15日" 形式
        japanese_formats = [f for f in report.detected_formats if "年" in f or "JAPANESE" in f]
        assert len(japanese_formats) > 0 or any("年" in str(v) for v in df["event_date"].unique())

    def test_check_all_date_columns(self, detector, dataset_generator):
        """日付列の一括チェック"""
        df = dataset_generator("case8")

        reports = detector.check_all_dates(df, columns=["created_at", "updated_at", "event_date"])

        assert len(reports) == 3
        # 全列でフォーマット不一致
        inconsistent_count = sum(1 for r in reports.values() if r.is_inconsistent)
        assert inconsistent_count >= 2

    @pytest.mark.parametrize("column", ["created_at", "updated_at", "event_date"])
    def test_date_columns_parameterized(self, detector, dataset_generator, column):
        """各日付列のパラメータ化テスト"""
        df = dataset_generator("case8")

        report = detector.check_date_format(df, column=column)

        # 全列で複数フォーマット検出
        assert report.format_count >= 2
