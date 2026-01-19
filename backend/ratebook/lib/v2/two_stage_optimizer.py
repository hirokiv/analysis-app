"""
二段階最適化エンジン - trust-constr（内点法）を使用

Stage 1: 制約違反の最小化（実現可能解の探索）
Stage 2: マージン最大化（制約を維持）
"""

from dataclasses import dataclass, field
from typing import Optional, Callable
import time
import numpy as np
from numpy.typing import NDArray
from scipy.optimize import minimize, NonlinearConstraint, Bounds
import logging

from .types import LogRateVector, RateVector, GradientVector
from .precomputed_data import PrecomputedData
from .rate_indexer import RateIndexer
from .gradients import (
    compute_objective_and_gradient,
    compute_constraint_and_gradient,
    ObjectiveResult,
)

logger = logging.getLogger(__name__)


@dataclass
class OptimizationConfig:
    """最適化設定"""

    # 収束判定
    gtol: float = 1e-8  # 勾配の収束判定
    xtol: float = 1e-8  # パラメータ変化の判定

    # 反復上限
    max_iter_stage1: int = 500
    max_iter_stage2: int = 1000

    # 信頼領域
    initial_tr_radius: float = 1.0

    # レート変動幅（±20%）
    rate_change_limit: float = 0.2

    # ログレベル (0=silent, 1=summary, 2=detail, 3=very detail)
    verbose: int = 1

    # 制約許容誤差
    constraint_tolerance: float = 0.01  # 1%


@dataclass
class IterationRecord:
    """イテレーション記録"""

    iteration: int
    stage: int
    margin: float
    cvr: float
    constraint_value: float
    loss: float
    grad_norm: float
    avg_price: float
    avg_price_ratio: float


@dataclass
class TwoStageResult:
    """二段階最適化の結果"""

    success: bool
    message: str

    # 最適化されたレート
    theta_opt: LogRateVector  # 最適化変数（対数空間）
    theta_full: LogRateVector  # 全レート（対数空間）
    rates: RateVector  # 全レート（元の空間）

    # Stage 1 結果
    stage1_success: bool
    stage1_iterations: int
    stage1_message: str

    # Stage 2 結果
    stage2_success: bool
    stage2_iterations: int
    stage2_message: str

    # 初期状態
    initial_margin: float
    initial_cvr: float

    # 最終評価
    final_margin: float
    final_cvr: float
    margin_improvement: float
    margin_improvement_pct: float
    constraint_satisfied: bool
    constraint_value: float

    # 計測
    total_time: float
    stage1_time: float
    stage2_time: float

    # 履歴
    iteration_history: list[dict] = field(default_factory=list)

    # デバッグ情報
    debug_info: dict = field(default_factory=dict)


class TwoStageOptimizer:
    """
    二段階最適化エンジン

    Stage 1: 制約違反の最小化（実現可能解の探索）
        目的: min ||max(0, target_vol - volume)||²
        制約: 境界制約のみ

    Stage 2: マージン最大化（制約付き）
        目的: max Margin
        制約: Volume >= target_volume
    """

    def __init__(
        self,
        data: PrecomputedData,
        rate_indexer: RateIndexer,
        config: Optional[OptimizationConfig] = None,
    ):
        self.data = data
        self.rate_indexer = rate_indexer
        self.config = config or OptimizationConfig()

        self._history: list[IterationRecord] = []
        self._iteration_count: int = 0
        self._current_stage: int = 0

    def optimize(
        self,
        initial_rates: RateVector,
    ) -> TwoStageResult:
        """
        二段階最適化を実行

        Parameters
        ----------
        initial_rates : RateVector
            初期レート係数（全レート）

        Returns
        -------
        TwoStageResult
        """
        start_time = time.time()
        self._history = []
        self._iteration_count = 0

        # 初期値を対数空間に変換し、最適化変数を抽出
        theta_init_opt = self.rate_indexer.get_initial_theta_opt(initial_rates)

        # 境界制約を取得
        theta_lb, theta_ub = self.rate_indexer.get_bounds(
            initial_rates,
            self.config.rate_change_limit,
        )
        scipy_bounds = Bounds(theta_lb, theta_ub)

        # 初期状態を評価
        theta_init_full = self.rate_indexer.opt_to_full_rates(theta_init_opt)
        init_result = compute_objective_and_gradient(
            theta_init_full, self.data, return_gradient=False
        )
        initial_margin = init_result.margin
        initial_cvr = init_result.cvr

        # デバッグ情報
        debug_info = {
            "n_customers": self.data.n_customers,
            "n_rates_full": self.rate_indexer.n_full,
            "n_rates_opt": self.rate_indexer.n_opt,
            "target_cvr": self.data.target_cvr,
            "target_volume": self.data.target_volume,
            "initial_cvr": initial_cvr,
            "initial_margin": initial_margin,
            "beta_0": self.data.beta_0,
            "beta_1": self.data.beta_1,
        }

        # ========== Stage 1: 実現可能解の探索 ==========
        stage1_start = time.time()
        self._current_stage = 1

        if self.data.target_volume is not None and initial_cvr < self.data.target_cvr:
            # 制約を満たしていない場合のみ Stage 1 を実行
            logger.info(
                f"Stage 1: Finding feasible solution "
                f"(current CVR {initial_cvr:.2%} < target {self.data.target_cvr:.2%})"
            )
            stage1_result = self._run_stage1(theta_init_opt, scipy_bounds)
            theta_feasible = stage1_result.x
            stage1_success = stage1_result.success
            stage1_message = str(stage1_result.message)
            stage1_iter = stage1_result.nit
        else:
            # 既に制約を満たしている場合はスキップ
            theta_feasible = theta_init_opt
            stage1_success = True
            stage1_message = "Constraint already satisfied" if self.data.target_volume else "No volume constraint"
            stage1_iter = 0

        stage1_time = time.time() - stage1_start

        # Stage 1 後の状態を確認
        theta_after_s1_full = self.rate_indexer.opt_to_full_rates(theta_feasible)
        s1_result = compute_objective_and_gradient(
            theta_after_s1_full, self.data, return_gradient=False
        )
        debug_info["stage1_cvr"] = s1_result.cvr
        debug_info["stage1_margin"] = s1_result.margin

        # ========== Stage 2: マージン最大化 ==========
        stage2_start = time.time()
        self._current_stage = 2

        logger.info(
            f"Stage 2: Maximizing margin "
            f"(starting CVR {s1_result.cvr:.2%}, margin {s1_result.margin:,.0f})"
        )
        stage2_result = self._run_stage2(theta_feasible, scipy_bounds)

        theta_optimal = stage2_result.x
        stage2_success = stage2_result.success
        stage2_message = str(stage2_result.message)
        stage2_iter = stage2_result.nit

        stage2_time = time.time() - stage2_start

        # ========== 最終評価 ==========
        theta_full = self.rate_indexer.opt_to_full_rates(theta_optimal)
        final_result = compute_objective_and_gradient(
            theta_full, self.data, return_gradient=False
        )

        # 制約チェック
        constraint_value = 0.0
        constraint_satisfied = True
        if self.data.target_volume is not None:
            actual_volume = final_result.conversions.sum()
            constraint_value = (actual_volume - self.data.target_volume) / self.data.n_customers
            constraint_satisfied = actual_volume >= self.data.target_volume * (1 - self.config.constraint_tolerance)

        # 改善率
        margin_improvement = final_result.margin - initial_margin
        margin_improvement_pct = (
            margin_improvement / abs(initial_margin) * 100
            if initial_margin != 0 else 0.0
        )

        total_time = time.time() - start_time

        # 全体の成功判定
        overall_success = stage2_success and constraint_satisfied

        # 履歴を変換
        iteration_history = [
            {
                "iteration": r.iteration,
                "stage": r.stage,
                "margin": r.margin,
                "cvr": r.cvr,
                "constraint_value": r.constraint_value,
                "loss": r.loss,
                "grad_norm": r.grad_norm,
                "avg_price": r.avg_price,
                "avg_price_ratio": r.avg_price_ratio,
            }
            for r in self._history
        ]

        # デバッグ情報を追加
        debug_info.update({
            "final_cvr": final_result.cvr,
            "final_margin": final_result.margin,
            "constraint_satisfied": constraint_satisfied,
            "constraint_value": constraint_value,
            "stage1_success": stage1_success,
            "stage2_success": stage2_success,
            "initial_prices_range": (
                float(init_result.prices.min()),
                float(init_result.prices.max()),
            ),
            "final_prices_range": (
                float(final_result.prices.min()),
                float(final_result.prices.max()),
            ),
            "initial_conversions": init_result.conversions.tolist(),
            "optimized_conversions": final_result.conversions.tolist(),
        })

        return TwoStageResult(
            success=overall_success,
            message=f"Stage1: {stage1_message}, Stage2: {stage2_message}",
            theta_opt=theta_optimal,
            theta_full=theta_full,
            rates=np.exp(theta_full),
            stage1_success=stage1_success,
            stage1_iterations=stage1_iter,
            stage1_message=stage1_message,
            stage2_success=stage2_success,
            stage2_iterations=stage2_iter,
            stage2_message=stage2_message,
            initial_margin=initial_margin,
            initial_cvr=initial_cvr,
            final_margin=final_result.margin,
            final_cvr=final_result.cvr,
            margin_improvement=margin_improvement,
            margin_improvement_pct=margin_improvement_pct,
            constraint_satisfied=constraint_satisfied,
            constraint_value=constraint_value,
            total_time=total_time,
            stage1_time=stage1_time,
            stage2_time=stage2_time,
            iteration_history=iteration_history,
            debug_info=debug_info,
        )

    def _run_stage1(
        self,
        theta0: LogRateVector,
        bounds: Bounds,
    ):
        """
        Stage 1: 制約違反の最小化

        目的: min ||max(0, target_vol - volume)||²
        """

        def stage1_objective(theta_opt):
            theta_full = self.rate_indexer.opt_to_full_rates(theta_opt)
            constraint, _ = compute_constraint_and_gradient(theta_full, self.data)

            # 制約違反量（負の場合のみペナルティ）
            violation = max(0, -constraint)
            loss = violation**2

            # 履歴記録
            result = compute_objective_and_gradient(
                theta_full, self.data, return_gradient=False
            )
            avg_price = float(result.prices.mean())
            avg_price_ratio = float((result.prices / self.data.reference_prices).mean())

            self._iteration_count += 1
            self._history.append(
                IterationRecord(
                    iteration=self._iteration_count,
                    stage=1,
                    margin=result.margin,
                    cvr=result.cvr,
                    constraint_value=constraint / self.data.n_customers,
                    loss=loss,
                    grad_norm=0.0,
                    avg_price=avg_price,
                    avg_price_ratio=avg_price_ratio,
                )
            )

            return loss

        def stage1_gradient(theta_opt):
            theta_full = self.rate_indexer.opt_to_full_rates(theta_opt)
            constraint, grad_full = compute_constraint_and_gradient(
                theta_full, self.data
            )

            if constraint >= 0:
                # 制約を満たしている場合は勾配0
                return np.zeros_like(theta_opt)

            # ∂(violation²)/∂θ = 2 * violation * ∂violation/∂θ
            #                  = 2 * (-constraint) * (-∂constraint/∂θ)
            #                  = -2 * constraint * ∂constraint/∂θ
            grad_opt = self.rate_indexer.full_to_opt_rates(grad_full)
            return -2 * constraint * grad_opt

        return minimize(
            stage1_objective,
            theta0,
            method="trust-constr",
            jac=stage1_gradient,
            bounds=bounds,
            options={
                "verbose": max(0, self.config.verbose - 1),
                "gtol": self.config.gtol,
                "xtol": self.config.xtol,
                "maxiter": self.config.max_iter_stage1,
                "initial_tr_radius": self.config.initial_tr_radius,
            },
        )

    def _run_stage2(
        self,
        theta0: LogRateVector,
        bounds: Bounds,
    ):
        """
        Stage 2: マージン最大化（制約付き）
        """

        def objective(theta_opt):
            theta_full = self.rate_indexer.opt_to_full_rates(theta_opt)
            result = compute_objective_and_gradient(
                theta_full, self.data, return_gradient=False
            )

            # 履歴記録
            constraint_val = 0.0
            if self.data.target_volume is not None:
                constraint_val = (
                    result.conversions.sum() - self.data.target_volume
                ) / self.data.n_customers

            avg_price = float(result.prices.mean())
            avg_price_ratio = float((result.prices / self.data.reference_prices).mean())

            self._iteration_count += 1
            self._history.append(
                IterationRecord(
                    iteration=self._iteration_count,
                    stage=2,
                    margin=result.margin,
                    cvr=result.cvr,
                    constraint_value=constraint_val,
                    loss=result.loss,
                    grad_norm=0.0,
                    avg_price=avg_price,
                    avg_price_ratio=avg_price_ratio,
                )
            )

            return result.loss

        def gradient(theta_opt):
            theta_full = self.rate_indexer.opt_to_full_rates(theta_opt)
            result = compute_objective_and_gradient(
                theta_full, self.data, return_gradient=True
            )
            return self.rate_indexer.full_to_opt_rates(result.gradient)

        # ボリューム制約
        constraints = []
        if self.data.target_volume is not None:

            def constraint_fun(theta_opt):
                theta_full = self.rate_indexer.opt_to_full_rates(theta_opt)
                val, _ = compute_constraint_and_gradient(theta_full, self.data)
                return val

            def constraint_jac(theta_opt):
                theta_full = self.rate_indexer.opt_to_full_rates(theta_opt)
                _, grad_full = compute_constraint_and_gradient(theta_full, self.data)
                return self.rate_indexer.full_to_opt_rates(grad_full)

            constraints.append(
                NonlinearConstraint(
                    constraint_fun,
                    lb=0.0,  # volume >= target
                    ub=np.inf,
                    jac=constraint_jac,
                )
            )

        return minimize(
            objective,
            theta0,
            method="trust-constr",
            jac=gradient,
            bounds=bounds,
            constraints=constraints,
            options={
                "verbose": max(0, self.config.verbose - 1),
                "gtol": self.config.gtol,
                "xtol": self.config.xtol,
                "maxiter": self.config.max_iter_stage2,
                "initial_tr_radius": self.config.initial_tr_radius,
            },
        )
