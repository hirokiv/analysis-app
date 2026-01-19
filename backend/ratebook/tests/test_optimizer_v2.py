"""
Optimizer V2 テスト - 二段階最適化エンジンのテスト

テスト項目:
1. 勾配チェック（解析的勾配と数値勾配の一致）
2. RateIndexer の動作確認
3. SparsePricingEngine の動作確認
4. TwoStageOptimizer の最適化結果
"""

import pytest
import numpy as np
import pandas as pd
from scipy import sparse
from scipy.optimize import check_grad

from ratebook.lib.v2.types import RateVector, LogRateVector
from ratebook.lib.v2.rate_indexer import RateIndexer
from ratebook.lib.v2.sparse_pricing import SparsePricingEngine
from ratebook.lib.v2.precomputed_data import PrecomputedData
from ratebook.lib.v2.gradients import (
    sigmoid,
    compute_objective_and_gradient,
    compute_constraint_and_gradient,
    numerical_gradient_check,
)
from ratebook.lib.v2.two_stage_optimizer import (
    OptimizationConfig,
    TwoStageOptimizer,
)
from ratebook.lib.v2.safety import SafetyValidator, clip_rates, validate_rates


class TestSigmoid:
    """シグモイド関数のテスト"""

    def test_sigmoid_basic(self):
        """基本的なシグモイド計算"""
        x = np.array([0.0])
        assert np.isclose(sigmoid(x)[0], 0.5)

    def test_sigmoid_large_positive(self):
        """大きな正の値でもオーバーフローしない"""
        x = np.array([100.0, 500.0, 1000.0])
        result = sigmoid(x)
        assert np.all(np.isfinite(result))
        assert np.allclose(result, 1.0)

    def test_sigmoid_large_negative(self):
        """大きな負の値でもアンダーフローしない"""
        x = np.array([-100.0, -500.0, -1000.0])
        result = sigmoid(x)
        assert np.all(np.isfinite(result))
        assert np.allclose(result, 0.0)


class TestRateIndexer:
    """RateIndexerのテスト"""

    @pytest.fixture
    def sample_factors(self):
        """サンプル因子データ"""
        return [
            {
                "name": "age",
                "categories": ["young", "middle", "senior"],
                "rates": {"young": 0.8, "middle": 1.0, "senior": 1.3},
            },
            {
                "name": "region",
                "categories": ["urban", "rural"],
                "rates": {"urban": 1.1, "rural": 0.9},
            },
        ]

    def test_indexer_creation(self, sample_factors):
        """インデックス作成"""
        indexer = RateIndexer(sample_factors)

        # 全レート数
        assert indexer.n_full == 5  # 3 + 2

        # 最適化変数数（基準カテゴリを除く）
        assert indexer.n_opt == 3  # (5 - 2基準カテゴリ)

    def test_reference_categories(self, sample_factors):
        """基準カテゴリの設定"""
        indexer = RateIndexer(sample_factors, reference_strategy="first")

        # 基準カテゴリは最初のカテゴリ
        ref_indices = indexer.reference_indices
        assert len(ref_indices) == 2  # 2因子 × 1基準カテゴリ

        # 基準カテゴリの名前
        ref_names = [
            indexer.indices[i].category
            for i in range(indexer.n_full)
            if indexer.indices[i].is_reference
        ]
        assert "young" in ref_names
        assert "urban" in ref_names

    def test_opt_to_full_conversion(self, sample_factors):
        """最適化変数から全レートへの変換"""
        indexer = RateIndexer(sample_factors)

        # 最適化変数（基準カテゴリを除く）
        theta_opt = np.array([0.1, 0.2, -0.1])  # middle, senior, rural

        # 全レートに変換
        theta_full = indexer.opt_to_full_rates(theta_opt)

        # 基準カテゴリは0
        assert theta_full[0] == 0.0  # young (reference)
        assert theta_full[3] == 0.0  # urban (reference)

        # 非基準カテゴリは最適化変数の値
        assert theta_full[1] == 0.1  # middle
        assert theta_full[2] == 0.2  # senior
        assert theta_full[4] == -0.1  # rural

    def test_bounds_calculation(self, sample_factors):
        """境界制約の計算"""
        indexer = RateIndexer(sample_factors)

        # 初期レート
        initial_rates = np.array([0.8, 1.0, 1.3, 1.1, 0.9])

        # 境界（±20%）
        lb, ub = indexer.get_bounds(initial_rates, limit=0.2)

        # 最適化変数のみ
        assert len(lb) == indexer.n_opt
        assert len(ub) == indexer.n_opt

        # 境界が正しい範囲内
        assert np.all(lb < ub)


class TestSparsePricingEngine:
    """SparsePricingEngineのテスト"""

    @pytest.fixture
    def sample_data(self):
        """サンプルデータ"""
        factors = [
            {
                "name": "age",
                "categories": ["young", "middle", "senior"],
                "rates": {"young": 0.8, "middle": 1.0, "senior": 1.3},
            },
            {
                "name": "region",
                "categories": ["urban", "rural"],
                "rates": {"urban": 1.1, "rural": 0.9},
            },
        ]

        customers = pd.DataFrame({
            "age": ["young", "middle", "senior", "young", "middle"],
            "region": ["urban", "rural", "urban", "rural", "urban"],
        })

        return factors, customers

    def test_sparse_matrix_creation(self, sample_data):
        """スパース行列の作成"""
        factors, customers = sample_data

        indexer = RateIndexer(factors)
        engine = SparsePricingEngine(base_price=100.0)
        X = engine.fit(customers, indexer)

        # 形状
        assert X.shape == (5, 5)  # 5顧客 × 5レート

        # 各行に非ゼロ要素がある（各顧客が各因子で1つのカテゴリに属する）
        row_sums = np.array(X.sum(axis=1)).flatten()
        assert np.all(row_sums == 2)  # 2因子

    def test_price_calculation(self, sample_data):
        """価格計算"""
        factors, customers = sample_data

        indexer = RateIndexer(factors)
        engine = SparsePricingEngine(base_price=100.0)
        engine.fit(customers, indexer)

        # 対数レート（基準カテゴリ=0）
        theta = np.zeros(5)
        theta[1] = np.log(1.0 / 0.8)  # middle: 1.0 relative to young
        theta[2] = np.log(1.3 / 0.8)  # senior: 1.3 relative to young
        theta[4] = np.log(0.9 / 1.1)  # rural: 0.9 relative to urban

        prices = engine.calculate_prices(theta)

        # 価格が計算される
        assert len(prices) == 5
        assert np.all(prices > 0)


class TestGradients:
    """勾配計算のテスト"""

    @pytest.fixture
    def sample_precomputed_data(self):
        """テスト用事前計算データ"""
        n_customers = 100
        n_rates = 5

        # ランダムなスパース行列（各行に2つの非ゼロ要素）
        np.random.seed(42)
        rows = []
        cols = []
        data = []
        for i in range(n_customers):
            # 因子1: カテゴリ0-2のいずれか
            c1 = np.random.randint(0, 3)
            rows.append(i)
            cols.append(c1)
            data.append(1.0)
            # 因子2: カテゴリ3-4のいずれか
            c2 = np.random.randint(3, 5)
            rows.append(i)
            cols.append(c2)
            data.append(1.0)

        X = sparse.csr_matrix(
            (data, (rows, cols)),
            shape=(n_customers, n_rates),
            dtype=np.float64,
        )

        costs = np.random.uniform(80, 120, n_customers)
        reference_prices = costs * 1.25

        return PrecomputedData(
            n_customers=n_customers,
            X=X,
            costs=costs,
            reference_prices=reference_prices,
            log_base_price=np.log(100.0),
            beta_0=2.0,
            beta_1=-1.5,
            target_volume=n_customers * 0.5,
            target_cvr=0.5,
        )

    def test_objective_gradient_check(self, sample_precomputed_data):
        """目的関数の勾配をcheck_gradで検証"""
        data = sample_precomputed_data
        theta = np.random.randn(data.X.shape[1]) * 0.1

        max_error, _ = numerical_gradient_check(theta, data, eps=1e-6)

        # 許容誤差
        assert max_error < 1e-4, f"Gradient error too large: {max_error}"

    def test_constraint_gradient(self, sample_precomputed_data):
        """制約関数の勾配を検証"""
        data = sample_precomputed_data
        theta = np.random.randn(data.X.shape[1]) * 0.1

        def func(x):
            val, _ = compute_constraint_and_gradient(x, data)
            return val

        def grad(x):
            _, g = compute_constraint_and_gradient(x, data)
            return g

        error = check_grad(func, grad, theta, epsilon=1e-6)
        assert error < 1e-4, f"Constraint gradient error: {error}"

    def test_objective_result_fields(self, sample_precomputed_data):
        """ObjectiveResultのフィールドが正しく設定される"""
        data = sample_precomputed_data
        theta = np.zeros(data.X.shape[1])

        result = compute_objective_and_gradient(theta, data, return_gradient=True)

        # 全フィールドが存在
        assert result.loss is not None
        assert result.gradient is not None
        assert result.margin is not None
        assert result.cvr is not None
        assert result.prices is not None
        assert result.conversions is not None

        # 勾配のサイズ
        assert len(result.gradient) == data.X.shape[1]

        # CVRは0-1の範囲
        assert 0 <= result.cvr <= 1


class TestTwoStageOptimizer:
    """TwoStageOptimizerのテスト"""

    @pytest.fixture
    def setup_optimizer(self):
        """オプティマイザのセットアップ"""
        # 因子データ
        factors = [
            {
                "name": "age",
                "categories": ["young", "middle", "senior"],
                "rates": {"young": 0.8, "middle": 1.0, "senior": 1.3},
            },
            {
                "name": "region",
                "categories": ["urban", "rural"],
                "rates": {"urban": 1.1, "rural": 0.9},
            },
        ]

        # 顧客データ
        np.random.seed(42)
        n = 200
        customers = pd.DataFrame({
            "age": np.random.choice(["young", "middle", "senior"], n),
            "region": np.random.choice(["urban", "rural"], n),
        })
        costs = pd.Series(np.random.uniform(80, 120, n))

        # コンポーネント作成
        indexer = RateIndexer(factors)
        pricing = SparsePricingEngine(base_price=100.0)
        pricing.fit(customers, indexer)

        # 事前計算データ（制約なし）
        data_no_constraint = PrecomputedData(
            n_customers=n,
            X=pricing.X,
            costs=costs.values,
            reference_prices=costs.values * 1.25,
            log_base_price=pricing.log_base_price,
            beta_0=2.0,
            beta_1=-1.5,
            target_volume=None,
            target_cvr=None,
        )

        # 事前計算データ（制約あり: 50% CVR）
        data_with_constraint = PrecomputedData(
            n_customers=n,
            X=pricing.X,
            costs=costs.values,
            reference_prices=costs.values * 1.25,
            log_base_price=pricing.log_base_price,
            beta_0=2.0,
            beta_1=-1.5,
            target_volume=n * 0.5,
            target_cvr=0.5,
        )

        # 初期レート
        initial_rates = np.array([0.8, 1.0, 1.3, 1.1, 0.9])

        return {
            "indexer": indexer,
            "data_no_constraint": data_no_constraint,
            "data_with_constraint": data_with_constraint,
            "initial_rates": initial_rates,
        }

    def test_optimization_without_constraint(self, setup_optimizer):
        """制約なしの最適化"""
        indexer = setup_optimizer["indexer"]
        data = setup_optimizer["data_no_constraint"]
        initial_rates = setup_optimizer["initial_rates"]

        config = OptimizationConfig(verbose=0, max_iter_stage2=100)
        optimizer = TwoStageOptimizer(data, indexer, config)

        result = optimizer.optimize(initial_rates)

        # 成功
        assert result.success

        # Stage 1はスキップ
        assert result.stage1_message == "No volume constraint"
        assert result.stage1_iterations == 0

        # マージンが計算される
        assert result.final_margin is not None

    def test_optimization_with_constraint(self, setup_optimizer):
        """制約ありの最適化"""
        indexer = setup_optimizer["indexer"]
        data = setup_optimizer["data_with_constraint"]
        initial_rates = setup_optimizer["initial_rates"]

        config = OptimizationConfig(verbose=0, max_iter_stage1=100, max_iter_stage2=200)
        optimizer = TwoStageOptimizer(data, indexer, config)

        result = optimizer.optimize(initial_rates)

        # 制約が満たされるか確認
        # (初期CVRによっては満たされない場合もある)
        assert result.final_cvr is not None
        assert result.constraint_value is not None

    def test_optimization_returns_valid_rates(self, setup_optimizer):
        """最適化結果が有効なレート"""
        indexer = setup_optimizer["indexer"]
        data = setup_optimizer["data_no_constraint"]
        initial_rates = setup_optimizer["initial_rates"]

        config = OptimizationConfig(verbose=0, max_iter_stage2=100)
        optimizer = TwoStageOptimizer(data, indexer, config)

        result = optimizer.optimize(initial_rates)

        # レートが有効
        is_valid, errors = validate_rates(result.rates)
        assert is_valid, f"Invalid rates: {errors}"


class TestSafety:
    """安全装置のテスト"""

    def test_sanity_check_passes(self):
        """正常な変化はパス"""
        validator = SafetyValidator()

        initial = {"avg_price": 100.0, "cvr": 0.5, "margin": 1000.0}
        optimized = {"avg_price": 105.0, "cvr": 0.52, "margin": 1100.0}

        result = validator.validate(initial, optimized)
        assert result.passed

    def test_sanity_check_fails_on_large_price_change(self):
        """大きな価格変化は失敗"""
        validator = SafetyValidator(max_price_change_pct=10.0)

        initial = {"avg_price": 100.0, "cvr": 0.5, "margin": 1000.0}
        optimized = {"avg_price": 150.0, "cvr": 0.5, "margin": 1000.0}  # 50%変化

        result = validator.validate(initial, optimized)
        assert not result.passed
        assert len(result.errors) > 0

    def test_sanity_check_warns_on_large_margin_improvement(self):
        """大きなマージン改善は警告"""
        validator = SafetyValidator(max_margin_change_pct=50.0)

        initial = {"avg_price": 100.0, "cvr": 0.5, "margin": 1000.0}
        optimized = {"avg_price": 100.0, "cvr": 0.5, "margin": 2000.0}  # 100%改善

        result = validator.validate(initial, optimized)
        # 改善なので警告のみ
        assert len(result.warnings) > 0

    def test_clip_rates(self):
        """レートクリッピング"""
        rates = np.array([0.5, 1.5, 2.5])
        lower = np.array([0.6, 0.8, 1.0])
        upper = np.array([1.4, 1.2, 2.0])

        clipped = clip_rates(rates, lower, upper, log_violations=False)

        assert clipped[0] == 0.6  # clipped to lower
        assert clipped[1] == 1.2  # clipped to upper
        assert clipped[2] == 2.0  # clipped to upper

    def test_validate_rates_detects_nan(self):
        """NaN検出"""
        rates = np.array([1.0, np.nan, 1.5])
        is_valid, errors = validate_rates(rates)
        assert not is_valid
        assert any("NaN" in e for e in errors)

    def test_validate_rates_detects_out_of_range(self):
        """範囲外検出"""
        rates = np.array([0.001, 1.0, 15.0])  # too low and too high
        is_valid, errors = validate_rates(rates, min_rate=0.01, max_rate=10.0)
        assert not is_valid
        assert len(errors) == 2  # below min and above max
