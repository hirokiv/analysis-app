"""
Issue Analyzer Tests - 統合スキャンのテスト
"""

import pytest
import pandas as pd
import numpy as np

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from cleansing.lib.analysis.issue_analyzer import (
    IssueAnalyzer,
    Issue,
    IssueType,
    IssueSeverity,
    ScanResult,
)


class TestIssueAnalyzer:
    """IssueAnalyzer の基本テスト"""

    def test_scan_empty_dataframe(self):
        """空のDataFrameをスキャン"""
        df = pd.DataFrame()
        analyzer = IssueAnalyzer(df)
        result = analyzer.scan_all()

        assert result.total_issues == 0
        assert isinstance(result, ScanResult)

    def test_scan_clean_dataframe(self):
        """クリーンなDataFrameをスキャン"""
        df = pd.DataFrame({
            "name": ["Alice", "Bob", "Charlie"],
            "age": [25, 30, 35],
            "score": [85.5, 90.0, 78.5],
        })

        analyzer = IssueAnalyzer(df)
        result = analyzer.scan_all()

        # クリーンなデータなので問題は少ないはず
        assert result.total_issues <= 1  # 軽微な問題のみ

    def test_scan_whitespace_issues(self):
        """空白問題の検出"""
        df = pd.DataFrame({
            "name": ["  Alice", "Bob  ", " Charlie "],
            "category": ["A", "B", "C"],
        })

        analyzer = IssueAnalyzer(df)
        result = analyzer.scan_all()

        # 空白問題が検出されるはず
        whitespace_issues = result.get_issues_by_type(IssueType.WHITESPACE)
        assert len(whitespace_issues) >= 1

        # 自動修正可能
        assert whitespace_issues[0].can_auto_fix == True
        assert whitespace_issues[0].fix_operation == "trim"

    def test_scan_pii_detection(self):
        """PII検出"""
        df = pd.DataFrame({
            "notes": [
                "連絡先: 090-1234-5678",
                "メール: test@example.com",
                "通常のメモ",
            ],
        })

        analyzer = IssueAnalyzer(df)
        result = analyzer.scan_all()

        # PII問題が検出されるはず
        pii_issues = result.get_issues_by_type(IssueType.PII_DETECTED)
        assert len(pii_issues) >= 1
        assert pii_issues[0].severity == IssueSeverity.CRITICAL

    def test_scan_high_null_rate(self):
        """高NULL率の検出"""
        df = pd.DataFrame({
            "value": [1, 2, None, None, None, None, None, None, None, None],
        })

        analyzer = IssueAnalyzer(df)
        result = analyzer.scan_all()

        # NULL問題が検出されるはず
        null_issues = result.get_issues_by_type(IssueType.NULL_SPIKE)
        assert len(null_issues) >= 1

    def test_scan_with_reference_data(self):
        """基準データありのスキャン"""
        df_ref = pd.DataFrame({
            "category": ["A", "B", "C"] * 100,
            "region": ["Tokyo", "Osaka", "Nagoya"] * 100,
        })

        df_cur = pd.DataFrame({
            "category": ["A", "B", "C", "Unknown", "Other"] * 60,
            "region": ["Tokyo", "Osaka", "Nagoya", "tokyo", "OSAKA"] * 60,
        })

        analyzer = IssueAnalyzer(df_cur, df_ref)
        result = analyzer.scan_all()

        # 新規ラベルまたは表記ゆれが検出されるはず
        new_label_issues = result.get_issues_by_type(IssueType.NEW_LABEL)
        label_typo_issues = result.get_issues_by_type(IssueType.LABEL_TYPO)

        assert len(new_label_issues) + len(label_typo_issues) >= 1

    def test_scan_result_methods(self):
        """ScanResult のメソッドテスト"""
        result = ScanResult()

        # 問題を追加
        result.add_issue(Issue(
            issue_type=IssueType.WHITESPACE,
            severity=IssueSeverity.WARNING,
            column="name",
            title="空白問題",
            description="テスト",
            can_auto_fix=True,
        ))

        result.add_issue(Issue(
            issue_type=IssueType.PII_DETECTED,
            severity=IssueSeverity.CRITICAL,
            column="notes",
            title="PII検出",
            description="テスト",
            can_auto_fix=True,
        ))

        result.add_issue(Issue(
            issue_type=IssueType.DISTRIBUTION_DRIFT,
            severity=IssueSeverity.INFO,
            column="category",
            title="分布変化",
            description="テスト",
            can_auto_fix=False,
        ))

        assert result.total_issues == 3
        assert result.critical_count == 1
        assert result.warning_count == 1
        assert result.info_count == 1

        # フィルタリング
        assert len(result.get_issues_by_severity(IssueSeverity.CRITICAL)) == 1
        assert len(result.get_issues_by_type(IssueType.WHITESPACE)) == 1
        assert len(result.get_issues_by_column("name")) == 1
        assert len(result.get_auto_fixable_issues()) == 2


class TestIssueAnalyzerWithTestCases:
    """8テストケースを使ったIssueAnalyzerのテスト"""

    @pytest.fixture
    def dataset_generator(self):
        """テストデータジェネレータ"""
        from cleansing.tests.conftest import (
            generate_case1_label_chaos,
            generate_case2_silent_drift,
            generate_case3_cardinality_explosion,
            generate_case4_type_null_corruption,
            generate_case5_logic_error,
            generate_case6_whitespace_issues,
            generate_case7_pii_leakage,
            generate_case8_date_format_inconsistency,
        )

        def generator(case_name):
            generators = {
                "case1": generate_case1_label_chaos,
                "case2": generate_case2_silent_drift,
                "case3": generate_case3_cardinality_explosion,
                "case4": generate_case4_type_null_corruption,
                "case5": generate_case5_logic_error,
                "case6": generate_case6_whitespace_issues,
                "case7": generate_case7_pii_leakage,
                "case8": generate_case8_date_format_inconsistency,
            }
            return generators[case_name]()

        return generator

    def test_case6_whitespace_detection(self, dataset_generator):
        """Case 6: 空白問題の検出"""
        df = dataset_generator("case6")

        analyzer = IssueAnalyzer(df)
        result = analyzer.scan_all()

        whitespace_issues = result.get_issues_by_type(IssueType.WHITESPACE)
        assert len(whitespace_issues) >= 1

    def test_case7_pii_detection(self, dataset_generator):
        """Case 7: PII検出"""
        df = dataset_generator("case7")

        analyzer = IssueAnalyzer(df)
        result = analyzer.scan_all()

        pii_issues = result.get_issues_by_type(IssueType.PII_DETECTED)
        assert len(pii_issues) >= 1
        assert pii_issues[0].severity == IssueSeverity.CRITICAL

    def test_case1_label_chaos_with_reference(self, dataset_generator):
        """Case 1: ラベル混乱の検出（基準データあり）"""
        df_ref, df_cur = dataset_generator("case1")

        analyzer = IssueAnalyzer(df_cur, df_ref)
        result = analyzer.scan_all()

        # 新規ラベルまたは表記ゆれが検出されるはず
        new_label_issues = result.get_issues_by_type(IssueType.NEW_LABEL)
        label_typo_issues = result.get_issues_by_type(IssueType.LABEL_TYPO)

        assert len(new_label_issues) + len(label_typo_issues) >= 1

    def test_case4_type_null_detection(self, dataset_generator):
        """Case 4: 型・NULL異常の検出"""
        df_ref, df_cur = dataset_generator("case4")

        analyzer = IssueAnalyzer(df_cur, df_ref)
        result = analyzer.scan_all()

        # 型エラーまたはNULLスパイクが検出されるはず
        type_issues = result.get_issues_by_type(IssueType.TYPE_MISMATCH)
        null_issues = result.get_issues_by_type(IssueType.NULL_SPIKE)

        assert len(type_issues) + len(null_issues) >= 1
