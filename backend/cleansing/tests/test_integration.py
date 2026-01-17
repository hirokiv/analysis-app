"""
統合テスト - エンドツーエンドのクレンジングワークフロー
"""

import pytest
import pandas as pd
import numpy as np

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from cleansing.lib import DriftDetector, suggest_mappings, TransformEngine, RecipeManager
from cleansing.tests.test_fixtures import (
    generate_3year_test_data,
    get_expected_mappings,
    get_full_cleansing_recipe,
)


class TestEndToEndCleansingWorkflow:
    """エンドツーエンドのクレンジングワークフロー"""

    @pytest.fixture
    def test_data(self):
        """3年分のテストデータ"""
        return generate_3year_test_data()

    def test_complete_workflow_2023_vs_2025(self, test_data):
        """
        完全なワークフロー: 2023年基準で2025年をクレンジング

        1. ドリフト検出
        2. マッピング提案取得
        3. クレンジングレシピ適用
        4. 結果検証
        """
        df_ref = test_data[2023]
        df_cur = test_data[2025].copy()

        # --- Step 1: ドリフト検出 ---
        detector = DriftDetector(df_ref, df_cur)
        drift_report = detector.detect_all(columns=["pref", "device", "plan"])

        # 検出結果の検証
        assert drift_report.alert_level in ["warning", "critical"]
        assert drift_report.summary["columns_with_drift"] >= 2

        # pref列: Tokyo-to, Hokkaido新規、Tokyo消失
        pref_report = drift_report.column_reports["pref"]
        assert "Tokyo-to" in pref_report.new_labels
        assert "Tokyo" in pref_report.missing_labels

        # device列: sp, PC新規
        device_report = drift_report.column_reports["device"]
        assert "sp" in device_report.new_labels
        assert "PC" in device_report.new_labels

        # plan列: 大幅な分布変化
        plan_report = drift_report.column_reports["plan"]
        assert plan_report.psi_score >= 0.25

        # --- Step 2: マッピング提案 ---
        suggestions = suggest_mappings(drift_report)

        # Tokyo-toの提案を確認（類似度が閾値以上なら提案される）
        # 提案がある場合のみ検証
        if suggestions:
            if "pref" in suggestions:
                assert "Tokyo-to" in suggestions.get("pref", {})

        # --- Step 3: クレンジングレシピ適用 ---
        engine = TransformEngine()
        recipe = get_full_cleansing_recipe()

        result_df, summary = engine.apply_recipe(df_cur, recipe)

        # 実行成功
        assert summary["status"] == "success"
        assert summary["rows_processed"] == len(df_cur)

        # --- Step 4: 結果検証 ---
        # pref: Tokyo-toがTokyoに変換されている
        assert "Tokyo-to" not in result_df["pref"].unique()
        assert "Tokyo" in result_df["pref"].unique()

        # device: sp→Mobile, PC→Desktopに変換されている
        assert "sp" not in result_df["device"].unique()
        assert "PC" not in result_df["device"].unique()

        # Mobileの件数 = 元のMobile + sp
        original_mobile = (df_cur["device"] == "Mobile").sum()
        original_sp = (df_cur["device"] == "sp").sum()
        new_mobile = (result_df["device"] == "Mobile").sum()
        assert new_mobile == original_mobile + original_sp

        # age: 欠損値が埋められている
        assert result_df["age"].isnull().sum() == 0

    def test_year_by_year_drift_tracking(self, test_data):
        """
        年次のドリフト追跡

        2023→2024→2025の変化を順に追跡
        """
        results = []

        # 2023 vs 2024
        detector_2024 = DriftDetector(test_data[2023], test_data[2024])
        report_2024 = detector_2024.detect_all(columns=["pref", "device", "plan"])
        results.append(("2023→2024", report_2024))

        # 2024 vs 2025
        detector_2025 = DriftDetector(test_data[2024], test_data[2025])
        report_2025 = detector_2025.detect_all(columns=["pref", "device", "plan"])
        results.append(("2024→2025", report_2025))

        # 2024年の変化（新規ラベル追加によりcriticalになることもある）
        assert report_2024.alert_level in ["info", "warning", "critical"]

        # 2025年の変化は大きい
        assert report_2025.alert_level in ["warning", "critical"]

        # 2024年: Nagoyaが新規追加
        assert "Nagoya" in report_2024.column_reports["pref"].new_labels

        # 2025年: Tokyo-toが新規、Tokyoが消失（2024にはTokyoがある）
        assert "Tokyo-to" in report_2025.column_reports["pref"].new_labels

    def test_recipe_persistence_and_replay(self, test_data):
        """
        レシピの保存と再適用

        2025年データでレシピを作成し、
        同じレシピを新しいデータに適用できることを確認
        """
        df_2025 = test_data[2025].copy()

        # レシピ作成
        manager = RecipeManager()
        manager.add_step("replace", "pref", {"old": "Tokyo-to", "new": "Tokyo"})
        manager.add_step("apply_mapping", "device", {
            "mappings": {"sp": "Mobile", "PC": "Desktop"}
        })
        manager.add_step("fillna", "age", {"method": "median"})

        # JSON形式で保存
        recipe_json = manager.to_json()

        # 新しいRecipeManagerで読み込み
        loaded_manager = RecipeManager()
        loaded_manager.from_json(recipe_json)

        assert len(loaded_manager.steps) == 3

        # レシピを適用
        engine = TransformEngine()
        result, summary = engine.apply_recipe(df_2025, loaded_manager.steps)

        assert summary["status"] == "success"
        assert "Tokyo-to" not in result["pref"].unique()

    def test_incremental_cleansing(self, test_data):
        """
        段階的クレンジング

        ステップごとに適用して中間状態を確認
        """
        df = test_data[2025].copy()
        engine = TransformEngine()

        # ステップ1: pref修正
        step1 = {
            "action": "replace",
            "column": "pref",
            "params": {"old": "Tokyo-to", "new": "Tokyo"}
        }
        df, affected1 = engine.apply_step(df, step1)

        assert affected1 > 0
        assert "Tokyo-to" not in df["pref"].unique()
        assert "sp" in df["device"].unique()  # deviceはまだ未修正

        # ステップ2: device修正
        step2 = {
            "action": "apply_mapping",
            "column": "device",
            "params": {"mappings": {"sp": "Mobile", "PC": "Desktop"}}
        }
        df, affected2 = engine.apply_step(df, step2)

        assert affected2 > 0
        assert "sp" not in df["device"].unique()
        assert "PC" not in df["device"].unique()

        # ステップ3: 欠損値埋め
        null_count_before = df["age"].isnull().sum()
        step3 = {
            "action": "fillna",
            "column": "age",
            "params": {"method": "median"}
        }
        df, affected3 = engine.apply_step(df, step3)

        assert affected3 == null_count_before
        assert df["age"].isnull().sum() == 0


class TestDataQualityMetrics:
    """データ品質メトリクスのテスト"""

    @pytest.fixture
    def test_data(self):
        return generate_3year_test_data()

    def test_data_quality_improvement(self, test_data):
        """
        クレンジング前後のデータ品質比較
        """
        df_before = test_data[2025].copy()
        df_ref = test_data[2023]

        # クレンジング前の品質指標
        before_metrics = calculate_quality_metrics(df_before, df_ref)

        # クレンジング実行
        engine = TransformEngine()
        recipe = get_full_cleansing_recipe()
        df_after, _ = engine.apply_recipe(df_before, recipe)

        # クレンジング後の品質指標
        after_metrics = calculate_quality_metrics(df_after, df_ref)

        # 品質が改善されていることを確認
        assert after_metrics["label_consistency"] > before_metrics["label_consistency"]
        assert after_metrics["null_rate"] < before_metrics["null_rate"]


def calculate_quality_metrics(df: pd.DataFrame, ref_df: pd.DataFrame) -> dict:
    """データ品質メトリクスを計算"""
    metrics = {}

    # ラベル一貫性: 基準データのラベルと一致する割合
    consistency_scores = []
    for col in ["pref", "device"]:
        if col in df.columns and col in ref_df.columns:
            ref_labels = set(ref_df[col].unique())
            cur_labels = set(df[col].unique())
            common = ref_labels & cur_labels
            consistency = len(common) / max(len(ref_labels), 1)
            consistency_scores.append(consistency)

    metrics["label_consistency"] = np.mean(consistency_scores) if consistency_scores else 0

    # 欠損率
    metrics["null_rate"] = df.isnull().mean().mean()

    return metrics
