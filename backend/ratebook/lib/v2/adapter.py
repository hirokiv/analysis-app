"""
V2オプティマイザーアダプター - 既存UIとの互換性を維持するラッパー

既存の `RatebookOptimizer` と同じインターフェースを提供しつつ、
内部では新しい二段階最適化エンジンを使用する。
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import Optional

from ..optimizer import OptimizationConstraints, OptimizationResult
from ..demand_model import DemandModel
from ..pricing import PricingEngine, Ratebook

from .rate_indexer import RateIndexer
from .sparse_pricing import SparsePricingEngine
from .precomputed_data import PrecomputedData
from .two_stage_optimizer import TwoStageOptimizer, OptimizationConfig, TwoStageResult
from .safety import SafetyValidator, clip_rates


class RatebookOptimizerV2:
    """
    レートブック最適化エンジン V2

    trust-constr（内点法）× 二段階最適化による安定した最適化

    既存の `RatebookOptimizer` と同じインターフェースを提供。

    Parameters
    ----------
    demand_model : DemandModel
        需要モデル（成約確率予測用）
    pricing_engine : PricingEngine
        価格計算エンジン
    constraints : OptimizationConstraints
        制約条件
    """

    def __init__(
        self,
        demand_model: DemandModel,
        pricing_engine: PricingEngine,
        constraints: Optional[OptimizationConstraints] = None,
    ):
        self.demand_model = demand_model
        self.pricing_engine = pricing_engine
        self.constraints = constraints or OptimizationConstraints()

    def optimize(
        self,
        customers: pd.DataFrame,
        costs: pd.Series,
        feature_columns: list[str],
        verbose: bool = False,
        reference_prices: np.ndarray = None,
    ) -> OptimizationResult:
        """
        レートブック最適化を実行（V2エンジン使用）

        Parameters
        ----------
        customers : pd.DataFrame
            顧客データ（属性情報）
        costs : pd.Series
            顧客ごとのコスト（純保険料）
        feature_columns : list[str]
            需要モデルの特徴量列
        verbose : bool
            詳細ログを出力するか
        reference_prices : np.ndarray
            price_ratio計算用の基準価格（顧客ごと）

        Returns
        -------
        OptimizationResult
            最適化結果（V1互換形式）
        """
        # 初期レート係数
        initial_rates = self.pricing_engine.get_rate_vector()
        rate_names = self.pricing_engine.get_rate_names()

        # 基準価格の設定
        if reference_prices is None:
            reference_prices = costs.values * 1.25

        # ========== V2コンポーネントの構築 ==========

        # 因子情報を抽出
        factors = []
        for factor in self.pricing_engine.ratebook.factors:
            factors.append({
                "name": factor.name,
                "categories": factor.categories,
                "rates": factor.rates,
            })

        # RateIndexer（基準カテゴリはrate=1.0のカテゴリ、なければ最初のカテゴリ）
        rate_indexer = RateIndexer(factors, reference_strategy="rate_one")

        # SparsePricingEngine
        sparse_pricing = SparsePricingEngine(
            base_price=self.pricing_engine.ratebook.base_price
        )
        sparse_pricing.fit(customers, rate_indexer)

        # PrecomputedData
        precomputed = PrecomputedData(
            n_customers=len(customers),
            X=sparse_pricing.X,
            costs=costs.values.astype(np.float64),
            reference_prices=reference_prices.astype(np.float64),
            log_base_price=sparse_pricing.log_base_price,
            beta_0=float(self.demand_model.intercept or 0.0),
            beta_1=float(self.demand_model.price_coefficient or 0.0),
            target_volume=(
                self.constraints.volume_target * len(customers)
                if self.constraints.volume_target is not None
                else None
            ),
            target_cvr=self.constraints.volume_target,
        )

        # OptimizationConfig
        config = OptimizationConfig(
            rate_change_limit=self.constraints.rate_change_limit,
            verbose=2 if verbose else 0,
            constraint_tolerance=self.constraints.volume_tolerance,
        )

        # ========== 二段階最適化を実行 ==========
        optimizer = TwoStageOptimizer(precomputed, rate_indexer, config)
        v2_result = optimizer.optimize(initial_rates)

        # ========== V1互換形式に変換 ==========
        return self._convert_to_v1_result(
            v2_result,
            rate_names,
            initial_rates,
            len(customers),
            reference_prices,
            precomputed,
        )

    def _convert_to_v1_result(
        self,
        v2_result: TwoStageResult,
        rate_names: list[str],
        initial_rates: np.ndarray,
        n_customers: int,
        reference_prices: np.ndarray,
        precomputed: PrecomputedData,
    ) -> OptimizationResult:
        """V2結果をV1互換形式に変換"""
        from .gradients import compute_objective_and_gradient

        # 初期状態と最適化後の価格・CVR情報を計算
        theta_initial = np.log(initial_rates)
        initial_result = compute_objective_and_gradient(
            theta_initial, precomputed, return_gradient=False
        )
        initial_prices = initial_result.prices
        initial_conversions = initial_result.conversions
        initial_price_ratio = initial_prices / reference_prices

        optimized_result = compute_objective_and_gradient(
            v2_result.theta_full, precomputed, return_gradient=False
        )
        optimized_prices = optimized_result.prices
        optimized_conversions = optimized_result.conversions
        optimized_price_ratio = optimized_prices / reference_prices

        # イテレーション履歴をV1形式に変換
        iteration_history = []
        for record in v2_result.iteration_history:
            iteration_history.append({
                "iteration": record["iteration"],
                "margin": record["margin"],
                "cvr": record["cvr"],
                "avg_price": record.get("avg_price", 0.0),
                "avg_price_ratio": record.get("avg_price_ratio", 0.0),
            })

        # デバッグ情報（V1互換キーを追加）
        debug_info = v2_result.debug_info.copy()
        debug_info.update({
            "optimizer_version": "v2",
            "stage1_iterations": v2_result.stage1_iterations,
            "stage2_iterations": v2_result.stage2_iterations,
            "stage1_time": v2_result.stage1_time,
            "stage2_time": v2_result.stage2_time,
            "total_time": v2_result.total_time,
            "target_cvr": debug_info.get("target_cvr"),
            "actual_cvr": v2_result.final_cvr,
            "constraint_satisfied": v2_result.constraint_satisfied,
            "constraint_violation": -v2_result.constraint_value if v2_result.constraint_value < 0 else 0,
            # V1互換キー
            "initial_prices_range": (float(initial_prices.min()), float(initial_prices.max())),
            "reference_prices_range": (float(reference_prices.min()), float(reference_prices.max())),
            "initial_price_ratio_range": (float(initial_price_ratio.min()), float(initial_price_ratio.max())),
            "initial_conversion_range": (float(initial_conversions.min()), float(initial_conversions.max())),
            "optimized_prices_range": (float(optimized_prices.min()), float(optimized_prices.max())),
            "optimized_price_ratio_range": (float(optimized_price_ratio.min()), float(optimized_price_ratio.max())),
            "optimized_conversion_range": (float(optimized_conversions.min()), float(optimized_conversions.max())),
            "initial_conversions": initial_conversions.tolist(),
            "optimized_conversions": optimized_conversions.tolist(),
            "initial_prices": initial_prices.tolist(),
            "optimized_prices": optimized_prices.tolist(),
            "initial_price_ratios": initial_price_ratio.tolist(),
            "optimized_price_ratios": optimized_price_ratio.tolist(),
            "volume_target": precomputed.target_volume,
            "initial_cvr": v2_result.initial_cvr,
            # 初期レート係数（Export用）
            "initial_rates": initial_rates.tolist(),
        })

        return OptimizationResult(
            success=v2_result.success,
            message=v2_result.message,
            optimized_rates=v2_result.rates,
            rate_names=rate_names,
            initial_margin=v2_result.initial_margin,
            optimized_margin=v2_result.final_margin,
            margin_improvement=v2_result.margin_improvement,
            margin_improvement_pct=v2_result.margin_improvement_pct,
            initial_volume=v2_result.initial_cvr * n_customers,
            optimized_volume=v2_result.final_cvr * n_customers,
            iterations=v2_result.stage1_iterations + v2_result.stage2_iterations,
            debug_info=debug_info,
            iteration_history=iteration_history,
        )

    def simulate_rate_change(
        self,
        customers: pd.DataFrame,
        costs: pd.Series,
        feature_columns: list[str],
        rate_name: str,
        new_rate: float,
    ) -> dict:
        """
        特定のレート係数変更の影響をシミュレート

        （V1と同じ実装を使用）
        """
        # 現在の状態を保存
        current_rates = self.pricing_engine.get_rate_vector()
        rate_names = self.pricing_engine.get_rate_names()

        # 現在の評価
        X = customers[feature_columns].values
        current_prices = self.pricing_engine.calculate_prices_batch(customers)
        current_conversions = self.demand_model.predict_conversion(X)
        current_margin = (current_conversions * (current_prices - costs)).sum()
        current_volume = current_conversions.sum()

        # レートを変更
        if rate_name in rate_names:
            idx = rate_names.index(rate_name)
            new_rates = current_rates.copy()
            new_rates[idx] = new_rate
            self.pricing_engine.set_rate_vector(new_rates)

            # 新しい評価
            new_prices = self.pricing_engine.calculate_prices_batch(customers)
            new_conversions = self.demand_model.predict_conversion(X)
            new_margin = (new_conversions * (new_prices - costs)).sum()
            new_volume = new_conversions.sum()

            # 元に戻す
            self.pricing_engine.set_rate_vector(current_rates)

            return {
                "rate_name": rate_name,
                "old_rate": current_rates[idx],
                "new_rate": new_rate,
                "margin_change": new_margin - current_margin,
                "margin_change_pct": (new_margin - current_margin) / abs(current_margin) * 100,
                "volume_change": new_volume - current_volume,
                "volume_change_pct": (new_volume - current_volume) / current_volume * 100,
            }

        return {"error": f"Rate '{rate_name}' not found"}
