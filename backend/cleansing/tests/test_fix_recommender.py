"""
Fix Recommender Tests - 修正提案のテスト
"""

import pytest
import pandas as pd
import numpy as np

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from cleansing.lib import (
    Issue, IssueType, IssueSeverity,
    FixRecommender, FixRecommendation, FixRiskLevel, FixExecutor,
)


class TestFixRecommender:
    """FixRecommender のテスト"""

    def test_whitespace_recommendations(self):
        """空白問題の修正提案"""
        df = pd.DataFrame({"name": ["  Alice", "Bob  ", " Charlie "]})

        issue = Issue(
            issue_type=IssueType.WHITESPACE,
            severity=IssueSeverity.WARNING,
            column="name",
            title="空白問題",
            description="空白が検出されました",
            affected_count=3,
            details={"leading_space": 2, "trailing_space": 2, "has_fullwidth": False, "has_invisible": False},
        )

        recommender = FixRecommender(df)
        recs = recommender.recommend(issue)

        assert len(recs) >= 1
        assert recs[0].operation == "trim"
        assert recs[0].risk_level == FixRiskLevel.SAFE

    def test_pii_recommendations(self):
        """PII問題の修正提案"""
        df = pd.DataFrame({"notes": ["Tel: 090-1234-5678", "Email: test@example.com"]})

        issue = Issue(
            issue_type=IssueType.PII_DETECTED,
            severity=IssueSeverity.CRITICAL,
            column="notes",
            title="PII検出",
            description="PII検出",
            affected_count=2,
            details={"pii_types": ["PHONE", "EMAIL"]},
        )

        recommender = FixRecommender(df)
        recs = recommender.recommend(issue)

        assert len(recs) >= 3  # 全マスク + 個別マスク×2 + 列削除
        assert recs[0].operation == "mask_pii"
        assert recs[0].risk_level == FixRiskLevel.SAFE

        # 高リスクの列削除オプションもある
        drop_recs = [r for r in recs if r.operation == "drop_column"]
        assert len(drop_recs) == 1
        assert drop_recs[0].risk_level == FixRiskLevel.HIGH
        assert drop_recs[0].requires_confirmation == True

    def test_label_typo_recommendations(self):
        """表記ゆれの修正提案"""
        df = pd.DataFrame({"category": ["Electronics", "Elec", "Books"]})

        issue = Issue(
            issue_type=IssueType.LABEL_TYPO,
            severity=IssueSeverity.WARNING,
            column="category",
            title="表記ゆれ",
            description="表記ゆれ検出",
            details={"similar_pairs": [{"from": "Elec", "to": "Electronics", "score": 0.75}]},
        )

        recommender = FixRecommender(df)
        recs = recommender.recommend(issue)

        assert len(recs) >= 2
        # 全マッピングと個別マッピング
        mapping_recs = [r for r in recs if r.operation == "apply_mapping"]
        assert len(mapping_recs) >= 2

    def test_null_recommendations(self):
        """NULL問題の修正提案"""
        df = pd.DataFrame({"value": [1.0, 2.0, np.nan, np.nan, 5.0]})

        issue = Issue(
            issue_type=IssueType.NULL_SPIKE,
            severity=IssueSeverity.WARNING,
            column="value",
            title="高NULL率",
            description="欠損値が多い",
            affected_count=2,
            details={"null_count": 2},
        )

        recommender = FixRecommender(df)
        recs = recommender.recommend(issue)

        assert len(recs) >= 3
        # 平均値、中央値、0で補完のオプション
        fill_methods = [r.params.get("method") or r.params.get("value") for r in recs if r.operation == "fill_na"]
        assert "mean" in fill_methods or 0 in fill_methods

    def test_range_recommendations(self):
        """範囲違反の修正提案"""
        df = pd.DataFrame({"age": [25, 30, -5, 200, 35]})

        issue = Issue(
            issue_type=IssueType.RANGE_VIOLATION,
            severity=IssueSeverity.WARNING,
            column="age",
            title="範囲外の値",
            description="年齢として不正",
            affected_count=2,
            details={"expected_min": 0, "expected_max": 150},
        )

        recommender = FixRecommender(df)
        recs = recommender.recommend(issue)

        assert len(recs) >= 2
        # クリップ、NULL化、行削除のオプション
        operations = [r.operation for r in recs]
        assert "clip" in operations or "nullify_outliers" in operations


class TestFixExecutor:
    """FixExecutor のテスト"""

    def test_execute_trim(self):
        """トリムの実行"""
        df = pd.DataFrame({"name": ["  Alice", "Bob  ", " Charlie "]})

        rec = FixRecommendation(
            fix_id="trim_name",
            title="トリム",
            description="空白除去",
            risk_level=FixRiskLevel.SAFE,
            operation="trim",
            params={"column": "name"},
        )

        executor = FixExecutor(df)
        result = executor.execute(rec)

        assert result["name"].tolist() == ["Alice", "Bob", "Charlie"]

    def test_execute_mask_pii(self):
        """PIIマスクの実行"""
        df = pd.DataFrame({"notes": ["Tel: 090-1234-5678"]})

        rec = FixRecommendation(
            fix_id="mask_pii_notes",
            title="PIIマスク",
            description="電話番号マスク",
            risk_level=FixRiskLevel.SAFE,
            operation="mask_pii",
            params={"column": "notes", "pii_types": ["PHONE"]},
        )

        executor = FixExecutor(df)
        result = executor.execute(rec)

        assert "090-1234-5678" not in result["notes"].iloc[0]
        assert "***" in result["notes"].iloc[0]

    def test_mask_pii_does_not_affect_dates(self):
        """日付形式がPIIとしてマスクされないことを確認"""
        df = pd.DataFrame({
            "calendar": ["20240115", "2024-01-15", "20231225", "イベント: 20240301"]
        })

        # 電話番号マスクを実行
        rec = FixRecommendation(
            fix_id="mask_phone",
            title="電話番号マスク",
            description="電話番号をマスク",
            risk_level=FixRiskLevel.SAFE,
            operation="mask_pii",
            params={"column": "calendar", "pii_types": ["PHONE"]},
        )

        executor = FixExecutor(df)
        result = executor.execute(rec)

        # 日付はそのまま残っているべき
        assert "20240115" in result["calendar"].iloc[0]
        assert "2024-01-15" in result["calendar"].iloc[1]
        assert "20231225" in result["calendar"].iloc[2]
        assert "20240301" in result["calendar"].iloc[3]

    def test_execute_apply_mapping(self):
        """マッピングの実行"""
        df = pd.DataFrame({"category": ["Elec", "Books", "Elec"]})

        rec = FixRecommendation(
            fix_id="map_category",
            title="マッピング",
            description="表記ゆれ修正",
            risk_level=FixRiskLevel.SAFE,
            operation="apply_mapping",
            params={"column": "category", "mappings": {"Elec": "Electronics"}},
        )

        executor = FixExecutor(df)
        result = executor.execute(rec)

        assert "Elec" not in result["category"].tolist()
        assert result["category"].tolist() == ["Electronics", "Books", "Electronics"]

    def test_execute_fill_na_mean(self):
        """平均値補完の実行"""
        df = pd.DataFrame({"value": [1.0, 2.0, np.nan, 4.0]})

        rec = FixRecommendation(
            fix_id="fill_mean_value",
            title="平均値補完",
            description="欠損値を平均で補完",
            risk_level=FixRiskLevel.MEDIUM,
            operation="fill_na",
            params={"column": "value", "method": "mean"},
        )

        executor = FixExecutor(df)
        result = executor.execute(rec)

        assert result["value"].isna().sum() == 0
        # 平均値は (1+2+4)/3 ≈ 2.33
        assert abs(result["value"].iloc[2] - 2.33) < 0.1

    def test_execute_clip(self):
        """クリップの実行"""
        df = pd.DataFrame({"age": [25, -5, 200, 35]})

        rec = FixRecommendation(
            fix_id="clip_age",
            title="クリップ",
            description="範囲内にクリップ",
            risk_level=FixRiskLevel.MEDIUM,
            operation="clip",
            params={"column": "age", "min": 0, "max": 150},
        )

        executor = FixExecutor(df)
        result = executor.execute(rec)

        assert result["age"].min() >= 0
        assert result["age"].max() <= 150
        assert result["age"].iloc[1] == 0  # -5 → 0
        assert result["age"].iloc[2] == 150  # 200 → 150

    def test_execute_drop_column(self):
        """列削除の実行"""
        df = pd.DataFrame({"name": ["Alice", "Bob"], "pii": ["secret", "data"]})

        rec = FixRecommendation(
            fix_id="drop_pii",
            title="列削除",
            description="PII列を削除",
            risk_level=FixRiskLevel.HIGH,
            operation="drop_column",
            params={"column": "pii"},
        )

        executor = FixExecutor(df)
        result = executor.execute(rec)

        assert "pii" not in result.columns
        assert "name" in result.columns

    def test_execute_group_rare_values(self):
        """レア値グループ化の実行"""
        # 100件中、A:50, B:30, C:15, D:3, E:2
        values = ["A"] * 50 + ["B"] * 30 + ["C"] * 15 + ["D"] * 3 + ["E"] * 2
        df = pd.DataFrame({"category": values})

        rec = FixRecommendation(
            fix_id="group_rare",
            title="レア値統合",
            description="1%未満を統合",
            risk_level=FixRiskLevel.MEDIUM,
            operation="group_rare_values",
            params={"column": "category", "threshold": 0.05, "other_label": "その他"},
        )

        executor = FixExecutor(df)
        result = executor.execute(rec)

        # D(3%), E(2%) は5%未満なので「その他」になる
        assert "D" not in result["category"].tolist()
        assert "E" not in result["category"].tolist()
        assert "その他" in result["category"].tolist()

    def test_preview(self):
        """プレビュー機能のテスト"""
        df = pd.DataFrame({"name": ["  Alice", "Bob", " Charlie "]})

        rec = FixRecommendation(
            fix_id="trim_name",
            title="トリム",
            description="空白除去",
            risk_level=FixRiskLevel.SAFE,
            operation="trim",
            params={"column": "name"},
        )

        executor = FixExecutor(df.copy())
        preview = executor.preview(rec, n_rows=5)

        # 変更がある行のみプレビューに含まれる
        assert len(preview) >= 2  # Alice, Charlie
        assert "変更前" in preview.columns
        assert "変更後" in preview.columns

    def test_preview_filter_values(self):
        """行削除のプレビュー機能テスト"""
        df = pd.DataFrame({
            "category": ["A", "B", "NewLabel1", "A", "NewLabel2", "B"]
        })

        rec = FixRecommendation(
            fix_id="filter_new_labels",
            title="新規ラベル行削除",
            description="新規ラベルを含む行を削除",
            risk_level=FixRiskLevel.HIGH,
            operation="filter_values",
            params={"column": "category", "exclude_values": ["NewLabel1", "NewLabel2"]},
        )

        executor = FixExecutor(df.copy())
        preview = executor.preview(rec, n_rows=5)

        # 削除される行がプレビューに含まれる
        assert len(preview) >= 2
        assert "削除される値" in preview.columns
        assert "状態" in preview.columns
        # NewLabel1, NewLabel2 が含まれていること
        deleted_values = preview["削除される値"].tolist()
        assert "NewLabel1" in deleted_values or "NewLabel2" in deleted_values

    def test_standardize_mixed_date_formats(self):
        """混在する日付フォーマットの標準化テスト"""
        df = pd.DataFrame({
            "date": [
                "2024-01-15",      # ISO
                "15/01/2024",      # EU
                "2024/01/15",      # Japan
                "Jan 15, 2024",    # Text
                "15-Jan-2024",     # Mixed
                "20240115",        # Compact
            ]
        })

        rec = FixRecommendation(
            fix_id="standardize_dates",
            title="ISO形式に標準化",
            description="日付をISO形式に統一",
            risk_level=FixRiskLevel.LOW,
            operation="standardize_date",
            params={"column": "date", "target_format": "%Y-%m-%d"},
        )

        executor = FixExecutor(df.copy())
        result = executor.execute(rec)

        # すべて2024-01-15に変換されるべき
        for val in result["date"]:
            assert val == "2024-01-15", f"Expected 2024-01-15, got {val}"
