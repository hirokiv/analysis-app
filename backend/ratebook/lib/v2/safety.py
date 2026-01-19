"""
安全装置 - 最適化結果の検証とフェイルセーフ

1. 事後クリッピング: 境界を微小に越える数値誤差を修正
2. サニティチェック: 異常な変化を検出しアラート
"""

from dataclasses import dataclass, field
from typing import Optional
import numpy as np
from numpy.typing import NDArray
import logging

logger = logging.getLogger(__name__)


@dataclass
class SanityCheckResult:
    """サニティチェック結果"""

    passed: bool
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)


class SafetyValidator:
    """
    最適化結果の安全性検証

    最適化前後の指標を比較し、異常を検出する。

    Parameters
    ----------
    max_price_change_pct : float
        許容最大価格変化率（デフォルト: 30%）
    max_cvr_change_pct : float
        許容最大CVR変化率（デフォルト: 50%）
    max_margin_change_pct : float
        許容最大マージン変化率（デフォルト: 100%）
    """

    def __init__(
        self,
        max_price_change_pct: float = 30.0,
        max_cvr_change_pct: float = 50.0,
        max_margin_change_pct: float = 100.0,
    ):
        self.max_price_change_pct = max_price_change_pct
        self.max_cvr_change_pct = max_cvr_change_pct
        self.max_margin_change_pct = max_margin_change_pct

    def validate(
        self,
        initial_metrics: dict,
        optimized_metrics: dict,
    ) -> SanityCheckResult:
        """
        最適化前後の指標を比較し、異常を検出

        Parameters
        ----------
        initial_metrics : dict
            初期状態の指標
            - avg_price: 平均価格
            - cvr: CVR
            - margin: マージン
        optimized_metrics : dict
            最適化後の指標

        Returns
        -------
        SanityCheckResult
        """
        warnings = []
        errors = []

        # 価格変化チェック
        if initial_metrics.get("avg_price", 0) > 0:
            price_change = (
                abs(
                    optimized_metrics.get("avg_price", 0)
                    - initial_metrics["avg_price"]
                )
                / initial_metrics["avg_price"]
                * 100
            )

            if price_change > self.max_price_change_pct:
                errors.append(
                    f"Price change {price_change:.1f}% exceeds limit "
                    f"{self.max_price_change_pct}%"
                )
            elif price_change > self.max_price_change_pct * 0.7:
                warnings.append(f"Price change {price_change:.1f}% is high")
        else:
            price_change = 0.0

        # CVR変化チェック
        if initial_metrics.get("cvr", 0) > 0:
            cvr_change = (
                abs(optimized_metrics.get("cvr", 0) - initial_metrics["cvr"])
                / initial_metrics["cvr"]
                * 100
            )

            if cvr_change > self.max_cvr_change_pct:
                errors.append(
                    f"CVR change {cvr_change:.1f}% exceeds limit "
                    f"{self.max_cvr_change_pct}%"
                )
        else:
            cvr_change = 0.0

        # マージン変化チェック
        if abs(initial_metrics.get("margin", 0)) > 0:
            margin_change = (
                optimized_metrics.get("margin", 0) - initial_metrics["margin"]
            ) / abs(initial_metrics["margin"]) * 100

            if abs(margin_change) > self.max_margin_change_pct:
                msg = (
                    f"Margin change {margin_change:.1f}% exceeds limit "
                    f"±{self.max_margin_change_pct}%"
                )
                if margin_change < 0:
                    errors.append(msg)
                else:
                    warnings.append(msg + " (improvement)")
        else:
            margin_change = 0.0

        # 負のマージンチェック
        if (
            optimized_metrics.get("margin", 0) < 0
            and initial_metrics.get("margin", 0) >= 0
        ):
            errors.append("Margin became negative after optimization")

        passed = len(errors) == 0

        return SanityCheckResult(
            passed=passed,
            warnings=warnings,
            errors=errors,
            metrics={
                "price_change_pct": price_change,
                "cvr_change_pct": cvr_change,
                "margin_change_pct": margin_change,
            },
        )


def clip_rates(
    rates: NDArray[np.float64],
    lower: NDArray[np.float64],
    upper: NDArray[np.float64],
    log_violations: bool = True,
) -> NDArray[np.float64]:
    """
    レート係数を境界内にクリップ

    ソルバーの数値誤差で境界を微小に越える場合があるため、
    最終出力前に必ずクリップする。

    Parameters
    ----------
    rates : NDArray[np.float64]
        レート係数
    lower : NDArray[np.float64]
        下限
    upper : NDArray[np.float64]
        上限
    log_violations : bool
        違反をログに出力するか

    Returns
    -------
    NDArray[np.float64]
        クリップされたレート係数
    """
    clipped = np.clip(rates, lower, upper)

    if log_violations:
        lower_violations = np.sum(rates < lower)
        upper_violations = np.sum(rates > upper)

        if lower_violations > 0 or upper_violations > 0:
            logger.warning(
                f"Clipped {lower_violations} lower and "
                f"{upper_violations} upper bound violations"
            )

    return clipped


def validate_rates(
    rates: NDArray[np.float64],
    min_rate: float = 0.01,
    max_rate: float = 10.0,
) -> tuple[bool, list[str]]:
    """
    レート係数の妥当性を検証

    Parameters
    ----------
    rates : NDArray[np.float64]
        レート係数
    min_rate : float
        最小許容値
    max_rate : float
        最大許容値

    Returns
    -------
    tuple[bool, list[str]]
        (有効か, エラーメッセージリスト)
    """
    errors = []

    # NaN/Inf チェック
    if np.any(np.isnan(rates)):
        errors.append(f"Found {np.sum(np.isnan(rates))} NaN values")

    if np.any(np.isinf(rates)):
        errors.append(f"Found {np.sum(np.isinf(rates))} Inf values")

    # 範囲チェック
    if np.any(rates < min_rate):
        n_violations = np.sum(rates < min_rate)
        min_val = rates[rates < min_rate].min()
        errors.append(
            f"{n_violations} rates below minimum {min_rate} (min: {min_val:.6f})"
        )

    if np.any(rates > max_rate):
        n_violations = np.sum(rates > max_rate)
        max_val = rates[rates > max_rate].max()
        errors.append(
            f"{n_violations} rates above maximum {max_rate} (max: {max_val:.6f})"
        )

    return len(errors) == 0, errors
