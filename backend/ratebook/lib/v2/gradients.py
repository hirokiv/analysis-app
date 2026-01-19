"""
解析的勾配計算 - 数値微分を排除し高速化と安定性を向上

目的関数: L(θ) = -Σᵢ Pᵢ(θ) × (priceᵢ(θ) - costᵢ)

ここで:
  Pᵢ(θ) = σ(β₀ + β₁ × price_ratioᵢ(θ))  [成約確率]
  price_ratioᵢ(θ) = priceᵢ(θ) / ref_priceᵢ
  priceᵢ(θ) = exp(log_base + Xᵢ @ θ)

勾配の連鎖律:
  ∂L/∂θⱼ = -Σᵢ [∂Pᵢ/∂θⱼ × marginᵢ + Pᵢ × ∂priceᵢ/∂θⱼ]
"""

from dataclasses import dataclass
from typing import Optional
import numpy as np
from numpy.typing import NDArray

from .types import LogRateVector, PriceVector, ConversionVector, GradientVector
from .precomputed_data import PrecomputedData


@dataclass
class ObjectiveResult:
    """目的関数と勾配の計算結果"""

    loss: float  # 目的関数値（最小化対象）
    gradient: Optional[GradientVector]  # 勾配
    margin: float  # 総マージン
    cvr: float  # 平均CVR
    prices: PriceVector  # 価格
    conversions: ConversionVector  # 成約確率


def sigmoid(x: NDArray[np.float64]) -> NDArray[np.float64]:
    """
    数値安定なシグモイド関数

    大きな正/負の値でもオーバーフローしない実装
    """
    return np.where(
        x >= 0,
        1 / (1 + np.exp(-x)),
        np.exp(x) / (1 + np.exp(x)),
    )


def compute_objective_and_gradient(
    theta: LogRateVector,
    data: PrecomputedData,
    return_gradient: bool = True,
) -> ObjectiveResult:
    """
    目的関数と勾配を同時計算

    Parameters
    ----------
    theta : LogRateVector
        対数レート係数 (n_rates,)
    data : PrecomputedData
        事前計算データ
    return_gradient : bool
        勾配を計算するか

    Returns
    -------
    ObjectiveResult
        目的関数値と勾配
    """
    # Forward pass
    # log_prices = log_base + X @ theta
    log_prices = data.log_base_price + data.X.dot(theta)
    prices = np.exp(log_prices)

    # price_ratio = price / ref_price
    price_ratio = prices / data.reference_prices

    # logit = beta_0 + beta_1 * price_ratio
    logit = data.beta_0 + data.beta_1 * price_ratio

    # P = sigmoid(logit)
    P = sigmoid(logit)

    # margin = P * (price - cost)
    margin_per_customer = P * (prices - data.costs)
    total_margin = margin_per_customer.sum()

    # Loss (最小化) = -total_margin
    loss = -total_margin

    # CVR
    cvr = P.mean()

    # 勾配計算
    gradient = None
    if return_gradient:
        # ∂P/∂price_ratio = P * (1-P) * beta_1
        dP_dpr = P * (1 - P) * data.beta_1

        # ∂price_ratio/∂price = 1 / ref_price
        dpr_dprice = 1 / data.reference_prices

        # 各項の係数を計算
        # ∂L/∂theta_j = -Σᵢ [dP/dtheta_j * (price_i - cost_i) + P_i * dprice/dtheta_j]
        #
        # dprice_dtheta_ij = X_ij * price_i
        # dP_dtheta_ij = dP_dpr_i * dpr_dprice_i * X_ij * price_i

        # 第1項の係数 (CVR変化による)
        # dP/dtheta * margin_contribution = dP_dpr * dpr_dprice * (price - cost) * price
        coef_cvr = dP_dpr * dpr_dprice * (prices - data.costs)

        # 第2項の係数 (価格変化による)
        # P * dprice/dtheta = P * price
        coef_price = P

        # 合計係数
        coef = coef_cvr + coef_price

        # ∂L/∂theta_j = -Σᵢ coef_i * X_ij * price_i
        #             = -(X.T @ (coef * price))
        gradient = -data.X.T.dot(coef * prices)

    return ObjectiveResult(
        loss=loss,
        gradient=gradient,
        margin=total_margin,
        cvr=cvr,
        prices=prices,
        conversions=P,
    )


def compute_constraint_and_gradient(
    theta: LogRateVector,
    data: PrecomputedData,
) -> tuple[float, GradientVector]:
    """
    ボリューム制約と勾配を計算

    制約: g(θ) = Σᵢ Pᵢ(θ) - target_volume >= 0

    Parameters
    ----------
    theta : LogRateVector
        対数レート係数 (n_rates,)
    data : PrecomputedData
        事前計算データ

    Returns
    -------
    tuple[float, GradientVector]
        (制約値, 勾配)
    """
    if data.target_volume is None:
        return 0.0, np.zeros_like(theta)

    # Forward pass
    log_prices = data.log_base_price + data.X.dot(theta)
    prices = np.exp(log_prices)
    price_ratio = prices / data.reference_prices
    logit = data.beta_0 + data.beta_1 * price_ratio
    P = sigmoid(logit)

    # 制約値: volume - target >= 0
    constraint = P.sum() - data.target_volume

    # 勾配
    # ∂g/∂theta_j = Σᵢ ∂P_i/∂theta_j
    #             = Σᵢ P_i(1-P_i) * beta_1 * (1/ref_i) * X_ij * price_i
    dP_dpr = P * (1 - P) * data.beta_1
    dpr_dprice = 1 / data.reference_prices
    coef = dP_dpr * dpr_dprice

    gradient = data.X.T.dot(coef * prices)

    return constraint, gradient


def numerical_gradient_check(
    theta: LogRateVector,
    data: PrecomputedData,
    eps: float = 1e-6,
) -> tuple[float, NDArray[np.float64]]:
    """
    数値微分による勾配チェック（テスト用）

    Parameters
    ----------
    theta : LogRateVector
        対数レート係数
    data : PrecomputedData
        事前計算データ
    eps : float
        有限差分のステップサイズ

    Returns
    -------
    tuple[float, NDArray]
        (最大誤差, 数値勾配)
    """
    # 解析的勾配
    result = compute_objective_and_gradient(theta, data, return_gradient=True)
    analytical_grad = result.gradient

    # 数値勾配
    numerical_grad = np.zeros_like(theta)
    for i in range(len(theta)):
        theta_plus = theta.copy()
        theta_plus[i] += eps
        loss_plus = compute_objective_and_gradient(
            theta_plus, data, return_gradient=False
        ).loss

        theta_minus = theta.copy()
        theta_minus[i] -= eps
        loss_minus = compute_objective_and_gradient(
            theta_minus, data, return_gradient=False
        ).loss

        numerical_grad[i] = (loss_plus - loss_minus) / (2 * eps)

    # 最大誤差
    max_error = np.max(np.abs(analytical_grad - numerical_grad))

    return max_error, numerical_grad
