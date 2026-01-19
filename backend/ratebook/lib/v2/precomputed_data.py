"""
事前計算データ - 最適化ループ内で不変なデータを事前に計算

ループ内で不変な値を初期化時に計算し、各イテレーションで再利用する。
"""

from dataclasses import dataclass, field
from typing import Optional
import numpy as np
from numpy.typing import NDArray
from scipy import sparse
import pandas as pd

from .types import PriceVector, ConversionVector


@dataclass
class PrecomputedData:
    """
    最適化ループ内で不変なデータを事前計算

    これらは初期化時に一度だけ計算され、
    各イテレーションで再利用される。
    """

    # 顧客数
    n_customers: int

    # スパース特徴量行列 (n_customers, n_rates)
    X: sparse.csr_matrix

    # コスト (n_customers,)
    costs: NDArray[np.float64]

    # 参照価格 (n_customers,) - price_ratio計算用
    reference_prices: NDArray[np.float64]

    # 対数ベース価格
    log_base_price: float

    # 需要モデルの係数
    beta_0: float  # 切片
    beta_1: float  # price_ratio係数

    # 目標ボリューム (制約あり時)
    target_volume: Optional[float] = None

    # 目標CVR（制約あり時）
    target_cvr: Optional[float] = None

    # 派生データ（post_initで計算）
    log_reference_prices: NDArray[np.float64] = field(default=None, repr=False)

    def __post_init__(self):
        """派生データを計算"""
        if self.log_reference_prices is None:
            self.log_reference_prices = np.log(self.reference_prices)

    @classmethod
    def from_dataframe(
        cls,
        customers: pd.DataFrame,
        costs: pd.Series,
        pricing_engine: "SparsePricingEngine",
        demand_model: "DemandModel",
        rate_indexer: "RateIndexer",
        volume_target: Optional[float] = None,
        reference_margin: float = 1.25,
    ) -> "PrecomputedData":
        """
        DataFrameから事前計算データを構築

        Parameters
        ----------
        customers : pd.DataFrame
            顧客データ
        costs : pd.Series
            コスト
        pricing_engine : SparsePricingEngine
            価格計算エンジン（fit済み）
        demand_model : DemandModel
            需要モデル
        rate_indexer : RateIndexer
            レートインデックス
        volume_target : Optional[float]
            CVR目標（例: 0.5 = 50%）
        reference_margin : float
            参照価格のマージン倍率（デフォルト: 1.25 = 25%マージン）

        Returns
        -------
        PrecomputedData
        """
        n = len(customers)

        # スパース行列を取得
        X = pricing_engine.X

        # 参照価格 = コスト × マージン倍率
        reference_prices = costs.values * reference_margin

        # 目標ボリューム
        target_vol = volume_target * n if volume_target is not None else None

        # 需要モデルの係数を取得
        beta_0 = demand_model.intercept if hasattr(demand_model, 'intercept') else 0.0
        beta_1 = demand_model.price_coefficient if hasattr(demand_model, 'price_coefficient') else 0.0

        # None対策
        if beta_0 is None:
            beta_0 = 0.0
        if beta_1 is None:
            beta_1 = 0.0

        return cls(
            n_customers=n,
            X=X,
            costs=costs.values.astype(np.float64),
            reference_prices=reference_prices.astype(np.float64),
            log_base_price=pricing_engine.log_base_price,
            beta_0=float(beta_0),
            beta_1=float(beta_1),
            target_volume=target_vol,
            target_cvr=volume_target,
        )

    def describe(self) -> dict:
        """データの概要を返す"""
        return {
            "n_customers": self.n_customers,
            "X_shape": self.X.shape,
            "X_nnz": self.X.nnz,
            "costs_range": (float(self.costs.min()), float(self.costs.max())),
            "ref_prices_range": (
                float(self.reference_prices.min()),
                float(self.reference_prices.max()),
            ),
            "log_base_price": self.log_base_price,
            "beta_0": self.beta_0,
            "beta_1": self.beta_1,
            "target_volume": self.target_volume,
            "target_cvr": self.target_cvr,
        }
