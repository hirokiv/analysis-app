"""
型定義 - 最適化エンジンで使用する型を定義

numpy.typingを使用して、入出力の次元と型を明示する。
"""

from typing import TypeAlias, Optional, Protocol
import numpy as np
from numpy.typing import NDArray

# 型エイリアス
RateVector: TypeAlias = NDArray[np.float64]  # (n_rates,) レート係数
LogRateVector: TypeAlias = NDArray[np.float64]  # (n_rates,) 対数レート係数
PriceVector: TypeAlias = NDArray[np.float64]  # (n_customers,) 価格
ConversionVector: TypeAlias = NDArray[np.float64]  # (n_customers,) 成約確率
GradientVector: TypeAlias = NDArray[np.float64]  # (n_rates,) 勾配


class DemandModelProtocol(Protocol):
    """需要モデルのインターフェース"""

    @property
    def intercept(self) -> float:
        """切片 β₀"""
        ...

    @property
    def price_coefficient(self) -> Optional[float]:
        """価格係数 β₁"""
        ...

    def predict_conversion(self, X: NDArray) -> ConversionVector:
        """成約確率を予測"""
        ...


class PricingEngineProtocol(Protocol):
    """価格計算エンジンのインターフェース"""

    def calculate_prices(self, theta: LogRateVector) -> PriceVector:
        """対数レート係数から価格を計算"""
        ...

    def calculate_log_prices(self, theta: LogRateVector) -> PriceVector:
        """対数価格を計算"""
        ...
