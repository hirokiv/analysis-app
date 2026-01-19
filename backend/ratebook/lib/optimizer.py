"""
Ratebook Optimizer - レートブック最適化エンジン

Larrard論文に基づく最適化アルゴリズムを実装。
"""

import numpy as np
import pandas as pd
from scipy.optimize import minimize, Bounds
from dataclasses import dataclass
from typing import Optional, Callable

from .demand_model import DemandModel
from .pricing import PricingEngine, Ratebook


@dataclass
class OptimizationConstraints:
    """最適化制約条件"""
    # レート係数の変動幅（例: 0.2 = ±20%）
    rate_change_limit: float = 0.2

    # 価格の変動幅（例: 0.3 = ±30%）
    price_change_limit: float = 0.3

    # ボリューム目標（None = 制約なし）
    volume_target: Optional[float] = None

    # ボリューム許容誤差
    volume_tolerance: float = 0.05


@dataclass
class OptimizationResult:
    """最適化結果"""
    success: bool
    message: str
    optimized_rates: np.ndarray
    rate_names: list[str]
    initial_margin: float
    optimized_margin: float
    margin_improvement: float
    margin_improvement_pct: float
    initial_volume: float
    optimized_volume: float
    iterations: int
    # デバッグ情報
    debug_info: dict = None
    # イテレーション履歴
    iteration_history: list = None

    def to_dataframe(self) -> pd.DataFrame:
        """最適化されたレート係数をDataFrameで取得"""
        return pd.DataFrame({
            "rate_name": self.rate_names,
            "optimized_rate": self.optimized_rates,
        })


class RatebookOptimizer:
    """
    レートブック最適化エンジン

    目的関数:
        Maximize: Σ_i P(conversion_i) × (P_i - C_i)

    制約条件:
        1. レート係数の変動幅: r_lower ≤ r ≤ r_upper
        2. 価格の変動幅: P_lower ≤ P ≤ P_upper
        3. ボリューム目標: Σ P(conversion) ≥ V_target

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
        constraints: OptimizationConstraints = None,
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
        レートブック最適化を実行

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
            price_ratio計算用の基準価格（顧客ごと）。Noneの場合はcosts * 1.25を使用

        Returns
        -------
        OptimizationResult
            最適化結果
        """
        # 初期レート係数
        initial_rates = self.pricing_engine.get_rate_vector()
        rate_names = self.pricing_engine.get_rate_names()

        # price_ratioが特徴量に含まれるかチェック
        use_price_ratio = "price_ratio" in feature_columns

        # 基準価格の設定（顧客ごとの公正価格）
        if reference_prices is None:
            # コストに標準マージン25%を加えたものを基準とする
            reference_prices = costs.values * 1.25

        def _build_features(prices: np.ndarray) -> np.ndarray:
            """価格から特徴量行列を構築"""
            if use_price_ratio:
                # price_ratioを計算：レートブック価格 / 顧客ごとの公正価格
                # これにより、サンプルデータと同じスケール（0.8〜1.3付近）になる
                price_ratio = prices / reference_prices
                return price_ratio.reshape(-1, 1)
            else:
                # customersから特徴量を取得
                return customers[feature_columns].values

        # 初期状態の評価
        initial_prices = self.pricing_engine.calculate_prices_batch(customers)
        X_initial = _build_features(initial_prices.values)
        initial_conversions = self.demand_model.predict_conversion(X_initial)
        initial_margins = initial_conversions * (initial_prices - costs)
        initial_total_margin = initial_margins.sum()
        initial_volume = initial_conversions.sum()

        # 制約条件の設定
        bounds = self._create_bounds(initial_rates)

        # イテレーション履歴を記録
        iteration_history = []
        iteration_count = [0]  # リストで囲んでクロージャ内で更新可能に

        # 目的関数（負の総マージン = 最小化）
        def objective(rates):
            self.pricing_engine.set_rate_vector(rates)
            prices = self.pricing_engine.calculate_prices_batch(customers)
            X = _build_features(prices.values)
            conversions = self.demand_model.predict_conversion(X)
            margins = conversions * (prices - costs)
            total_margin = margins.sum()

            # 履歴に記録
            iteration_count[0] += 1
            iteration_history.append({
                "iteration": iteration_count[0],
                "margin": float(total_margin),
                "cvr": float(conversions.mean()),
                "avg_price": float(prices.mean()),
                "avg_price_ratio": float((prices.values / reference_prices).mean()),
            })

            return -total_margin

        # デバッグ情報を収集
        initial_pr = initial_prices.values / reference_prices
        n_customers = len(customers)
        initial_cvr = initial_volume / n_customers

        debug_info = {
            "initial_prices_range": (float(initial_prices.min()), float(initial_prices.max())),
            "reference_prices_range": (float(reference_prices.min()), float(reference_prices.max())),
            "initial_price_ratio_range": (float(initial_pr.min()), float(initial_pr.max())),
            "initial_conversion_range": (float(initial_conversions.min()), float(initial_conversions.max())),
            "volume_target": self.constraints.volume_target,
            "initial_cvr": initial_cvr,
        }

        # 実現可能性チェック: γが初期CVRより高い場合、価格を下げる必要がある
        if self.constraints.volume_target is not None:
            target_cvr = self.constraints.volume_target
            if target_cvr > initial_cvr:
                debug_info["needs_price_reduction"] = True
                debug_info["cvr_gap_to_target"] = target_cvr - initial_cvr

            # 下限レートでの最大CVRを推定
            limit = self.constraints.rate_change_limit
            lower_rates = initial_rates * (1 - limit)
            lower_rates = np.maximum(lower_rates, 0.01)
            self.pricing_engine.set_rate_vector(lower_rates)
            lower_prices = self.pricing_engine.calculate_prices_batch(customers)
            lower_X = _build_features(lower_prices.values)
            lower_conversions = self.demand_model.predict_conversion(lower_X)
            max_achievable_cvr = lower_conversions.mean()
            debug_info["max_achievable_cvr"] = float(max_achievable_cvr)

            # 元に戻す
            self.pricing_engine.set_rate_vector(initial_rates)

            if target_cvr > max_achievable_cvr:
                debug_info["target_infeasible"] = True

        # ボリューム制約（γ: 平均CVRの下限）
        constraints_list = []
        target_volume = None
        if self.constraints.volume_target is not None:
            # 制約: Σ P(conversion) / n >= γ
            # つまり: Σ P(conversion) - γ * n >= 0
            target_volume = self.constraints.volume_target * n_customers

            def volume_constraint(rates):
                self.pricing_engine.set_rate_vector(rates)
                prices = self.pricing_engine.calculate_prices_batch(customers)
                X = _build_features(prices.values)
                conversions = self.demand_model.predict_conversion(X)
                return conversions.sum() - target_volume

            constraints_list.append({
                'type': 'ineq',
                'fun': volume_constraint
            })
            debug_info["target_volume"] = target_volume
            debug_info["target_cvr"] = self.constraints.volume_target

        # 最適化実行
        result = minimize(
            objective,
            x0=initial_rates.copy(),
            method="SLSQP",
            bounds=bounds,
            constraints=constraints_list if constraints_list else (),
            options={
                "maxiter": 2000,
                "ftol": 1e-10,
                "disp": verbose,
            },
        )

        # 制約が満たされていない場合、ペナルティ法で再最適化
        if target_volume is not None:
            self.pricing_engine.set_rate_vector(result.x)
            check_prices = self.pricing_engine.calculate_prices_batch(customers)
            check_X = _build_features(check_prices.values)
            check_conversions = self.demand_model.predict_conversion(check_X)
            check_volume = check_conversions.sum()
            check_margin = (check_conversions * (check_prices - costs)).sum()

            if check_volume < target_volume * 0.99:  # 1%以上の違反
                # ペナルティ法で再最適化
                # ペナルティ重みはマージンのスケールに合わせる
                base_penalty = abs(check_margin) / n_customers if check_margin != 0 else 1e4

                best_result = result
                best_margin = check_margin
                best_volume = check_volume

                for penalty_multiplier in [10, 100, 1000]:
                    penalty_weight = base_penalty * penalty_multiplier

                    def penalized_objective(rates, pw=penalty_weight):
                        self.pricing_engine.set_rate_vector(rates)
                        prices = self.pricing_engine.calculate_prices_batch(customers)
                        X = _build_features(prices.values)
                        conversions = self.demand_model.predict_conversion(X)
                        margins = conversions * (prices - costs)
                        total_margin = margins.sum()

                        # ボリューム制約違反にペナルティ
                        volume_gap = max(0, target_volume - conversions.sum())
                        penalty = pw * volume_gap

                        return -total_margin + penalty

                    try_result = minimize(
                        penalized_objective,
                        x0=result.x,  # 元の結果から開始
                        method="SLSQP",
                        bounds=bounds,
                        options={"maxiter": 500, "ftol": 1e-9, "disp": False},
                    )

                    # 結果を評価
                    self.pricing_engine.set_rate_vector(try_result.x)
                    try_prices = self.pricing_engine.calculate_prices_batch(customers)
                    try_X = _build_features(try_prices.values)
                    try_conversions = self.demand_model.predict_conversion(try_X)
                    try_volume = try_conversions.sum()
                    try_margin = (try_conversions * (try_prices - costs)).sum()

                    # 制約を満たしつつマージンが最大の解を選択
                    if try_volume >= target_volume * 0.99:
                        if try_margin > best_margin or best_volume < target_volume * 0.99:
                            best_result = try_result
                            best_margin = try_margin
                            best_volume = try_volume
                    elif try_volume > best_volume and best_volume < target_volume * 0.99:
                        # まだ制約を満たせていない場合、より良い解を採用
                        best_result = try_result
                        best_margin = try_margin
                        best_volume = try_volume

                    if best_volume >= target_volume * 0.99:
                        break

                result = best_result
                debug_info["used_penalty_method"] = True
                debug_info["penalty_best_volume"] = float(best_volume)
                debug_info["penalty_best_margin"] = float(best_margin)

        # 最適化後の評価
        self.pricing_engine.set_rate_vector(result.x)
        optimized_prices = self.pricing_engine.calculate_prices_batch(customers)
        X_optimized = _build_features(optimized_prices.values)
        optimized_conversions = self.demand_model.predict_conversion(X_optimized)
        optimized_margins = optimized_conversions * (optimized_prices - costs)
        optimized_total_margin = optimized_margins.sum()
        optimized_volume = optimized_conversions.sum()

        # デバッグ: 最適化後の情報を追加
        optimized_pr = optimized_prices.values / reference_prices
        actual_cvr = optimized_volume / n_customers
        constraint_satisfied = True
        constraint_violation = 0.0
        if target_volume is not None:
            constraint_violation = (target_volume - optimized_volume) / n_customers  # CVR単位での違反量
            constraint_satisfied = optimized_volume >= target_volume * 0.99  # 1%の許容誤差

        debug_info.update({
            "optimized_prices_range": (float(optimized_prices.min()), float(optimized_prices.max())),
            "optimized_price_ratio_range": (float(optimized_pr.min()), float(optimized_pr.max())),
            "optimized_conversion_range": (float(optimized_conversions.min()), float(optimized_conversions.max())),
            "rate_changes_pct": ((result.x - initial_rates) / initial_rates * 100).tolist(),
            "actual_cvr": actual_cvr,
            "constraint_satisfied": constraint_satisfied,
            "constraint_violation": constraint_violation,
            "scipy_success": result.success,
            "scipy_message": result.message,
            # 個々人のCVR分布データ
            "initial_conversions": initial_conversions.tolist(),
            "optimized_conversions": optimized_conversions.tolist(),
        })

        # 元のレートに戻す
        self.pricing_engine.set_rate_vector(initial_rates)

        return OptimizationResult(
            success=result.success,
            message=result.message,
            optimized_rates=result.x,
            rate_names=rate_names,
            initial_margin=initial_total_margin,
            optimized_margin=optimized_total_margin,
            margin_improvement=optimized_total_margin - initial_total_margin,
            margin_improvement_pct=(optimized_total_margin - initial_total_margin) / abs(initial_total_margin) * 100,
            initial_volume=initial_volume,
            optimized_volume=optimized_volume,
            iterations=result.nit,
            debug_info=debug_info,
            iteration_history=iteration_history,
        )

    def _create_bounds(self, initial_rates: np.ndarray) -> Bounds:
        """制約条件からBoundsを作成"""
        limit = self.constraints.rate_change_limit
        lower = initial_rates * (1 - limit)
        upper = initial_rates * (1 + limit)

        # レート係数は正の値
        lower = np.maximum(lower, 0.01)

        return Bounds(lower, upper)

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

        Parameters
        ----------
        customers : pd.DataFrame
            顧客データ
        costs : pd.Series
            コスト
        feature_columns : list[str]
            特徴量列
        rate_name : str
            変更するレート名（"因子名_カテゴリ"形式）
        new_rate : float
            新しいレート係数

        Returns
        -------
        dict
            シミュレーション結果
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
