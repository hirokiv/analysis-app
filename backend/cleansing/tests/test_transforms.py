"""
変換操作のユニットテスト
"""

import pytest
import pandas as pd
import numpy as np

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from cleansing.lib import (
    TransformEngine,
    apply_replace,
    apply_fillna,
    apply_drop_column,
    apply_cast_type,
    apply_mapping,
    apply_trim,
    RecipeManager,
    format_step_description,
)
from cleansing.tests.test_fixtures import (
    generate_3year_test_data,
    get_full_cleansing_recipe,
    get_expected_cleansed_data_stats,
)


class TestReplaceTransform:
    """値置換のテスト"""

    def test_replace_single_value(self):
        """単一値の置換"""
        df = pd.DataFrame({"col": ["A", "B", "A", "C"]})

        result = apply_replace(df, "col", {"old": "A", "new": "X"})

        assert result["col"].tolist() == ["X", "B", "X", "C"]

    def test_replace_does_not_modify_original(self):
        """元のDataFrameは変更されない"""
        df = pd.DataFrame({"col": ["A", "B"]})
        original = df.copy()

        apply_replace(df, "col", {"old": "A", "new": "X"})

        pd.testing.assert_frame_equal(df, original)

    def test_replace_no_match(self):
        """マッチしない場合"""
        df = pd.DataFrame({"col": ["A", "B", "C"]})

        result = apply_replace(df, "col", {"old": "Z", "new": "X"})

        assert result["col"].tolist() == ["A", "B", "C"]


class TestFillnaTransform:
    """欠損値埋めのテスト"""

    def test_fillna_with_value(self):
        """固定値で埋める"""
        df = pd.DataFrame({"col": ["A", None, "B", None]})

        result = apply_fillna(df, "col", {"method": "value", "value": "X"})

        assert result["col"].tolist() == ["A", "X", "B", "X"]

    def test_fillna_with_mean(self):
        """平均値で埋める"""
        df = pd.DataFrame({"col": [10.0, 20.0, None, 30.0]})

        result = apply_fillna(df, "col", {"method": "mean"})

        assert result["col"].isnull().sum() == 0
        assert result["col"].iloc[2] == 20.0  # mean of 10, 20, 30

    def test_fillna_with_median(self):
        """中央値で埋める"""
        df = pd.DataFrame({"col": [10.0, 20.0, None, 100.0]})

        result = apply_fillna(df, "col", {"method": "median"})

        assert result["col"].isnull().sum() == 0
        assert result["col"].iloc[2] == 20.0  # median

    def test_fillna_with_mode(self):
        """最頻値で埋める"""
        df = pd.DataFrame({"col": ["A", "A", None, "B"]})

        result = apply_fillna(df, "col", {"method": "mode"})

        assert result["col"].iloc[2] == "A"


class TestDropColumnTransform:
    """列削除のテスト"""

    def test_drop_single_column(self):
        """単一列削除"""
        df = pd.DataFrame({"a": [1], "b": [2], "c": [3]})

        result = apply_drop_column(df, "b", {})

        assert list(result.columns) == ["a", "c"]

    def test_drop_multiple_columns(self):
        """複数列削除"""
        df = pd.DataFrame({"a": [1], "b": [2], "c": [3]})

        result = apply_drop_column(df, None, {"columns": ["a", "c"]})

        assert list(result.columns) == ["b"]

    def test_drop_nonexistent_column(self):
        """存在しない列（エラーにならない）"""
        df = pd.DataFrame({"a": [1], "b": [2]})

        result = apply_drop_column(df, "z", {})

        assert list(result.columns) == ["a", "b"]


class TestMappingTransform:
    """マッピング適用のテスト"""

    def test_apply_mapping_single(self):
        """単一マッピング"""
        df = pd.DataFrame({"col": ["sp", "Mobile", "sp"]})

        result = apply_mapping(df, "col", {"mappings": {"sp": "Mobile"}})

        assert result["col"].tolist() == ["Mobile", "Mobile", "Mobile"]

    def test_apply_mapping_multiple(self):
        """複数マッピング"""
        df = pd.DataFrame({"col": ["sp", "PC", "Mobile", "Desktop"]})

        result = apply_mapping(df, "col", {
            "mappings": {"sp": "Mobile", "PC": "Desktop"}
        })

        assert result["col"].tolist() == ["Mobile", "Desktop", "Mobile", "Desktop"]


class TestTrimTransform:
    """空白除去のテスト"""

    def test_trim_both(self):
        """両端空白除去"""
        df = pd.DataFrame({"col": ["  A  ", " B", "C "]})

        result = apply_trim(df, "col", {"side": "both"})

        assert result["col"].tolist() == ["A", "B", "C"]


class TestTransformEngine:
    """TransformEngine統合テスト"""

    @pytest.fixture
    def engine(self):
        return TransformEngine()

    @pytest.fixture
    def test_data(self):
        return generate_3year_test_data()

    def test_apply_single_step(self, engine):
        """単一ステップ適用"""
        df = pd.DataFrame({"col": ["A", "B", "A"]})
        step = {
            "action": "replace",
            "column": "col",
            "params": {"old": "A", "new": "X"}
        }

        result, affected = engine.apply_step(df, step)

        assert affected == 2
        assert result["col"].tolist() == ["X", "B", "X"]

    def test_apply_recipe(self, engine):
        """レシピ（複数ステップ）適用"""
        df = pd.DataFrame({
            "col1": ["A", "B", "A"],
            "col2": [1.0, None, 3.0]
        })
        steps = [
            {"id": 1, "action": "replace", "column": "col1", "params": {"old": "A", "new": "X"}},
            {"id": 2, "action": "fillna", "column": "col2", "params": {"method": "mean"}}
        ]

        result, summary = engine.apply_recipe(df, steps)

        assert summary["status"] == "success"
        assert result["col1"].tolist() == ["X", "B", "X"]
        assert result["col2"].isnull().sum() == 0

    def test_full_cleansing_recipe(self, engine, test_data):
        """完全なクレンジングレシピの適用"""
        df = test_data[2025]
        recipe = get_full_cleansing_recipe()
        expected = get_expected_cleansed_data_stats()

        result, summary = engine.apply_recipe(df, recipe)

        assert summary["status"] == "success"

        # pref: Tokyo-toが消えている
        assert "Tokyo-to" not in result["pref"].unique()
        assert "Tokyo" in result["pref"].unique()

        # device: sp/PCが消えている
        assert "sp" not in result["device"].unique()
        assert "PC" not in result["device"].unique()
        assert "Mobile" in result["device"].unique()
        assert "Desktop" in result["device"].unique()

        # age: 欠損なし
        assert result["age"].isnull().sum() == 0

    def test_unknown_action_raises_error(self, engine):
        """未知のアクションでエラー"""
        df = pd.DataFrame({"col": [1]})
        step = {"action": "unknown_action", "column": "col", "params": {}}

        with pytest.raises(ValueError, match="Unknown action"):
            engine.apply_step(df, step)


class TestRecipeManager:
    """RecipeManagerのテスト"""

    def test_add_step(self):
        """ステップ追加"""
        manager = RecipeManager()

        step = manager.add_step("replace", "col", {"old": "A", "new": "B"})

        assert step["id"] == 1
        assert step["action"] == "replace"
        assert len(manager.steps) == 1

    def test_remove_step(self):
        """ステップ削除"""
        manager = RecipeManager()
        manager.add_step("replace", "col", {"old": "A", "new": "B"})
        manager.add_step("fillna", "col2", {"method": "mean"})

        result = manager.remove_step(1)

        assert result is True
        assert len(manager.steps) == 1
        assert manager.steps[0]["action"] == "fillna"

    def test_to_json_and_from_json(self):
        """JSON変換"""
        manager = RecipeManager()
        manager.add_step("replace", "col", {"old": "A", "new": "B"})

        json_str = manager.to_json()

        new_manager = RecipeManager()
        new_manager.from_json(json_str)

        assert len(new_manager.steps) == 1
        assert new_manager.steps[0]["action"] == "replace"

    def test_format_step_description(self):
        """ステップ説明文生成"""
        step = {
            "action": "replace",
            "column": "device",
            "params": {"old": "sp", "new": "Mobile"}
        }

        desc = format_step_description(step)

        assert "device" in desc
        assert "sp" in desc
        assert "Mobile" in desc
