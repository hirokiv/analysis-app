"""
スパース行列を用いた価格計算エンジン

大規模データでのメモリ効率と計算速度を向上させる。

価格計算（対数空間）:
    log(P) = log(P_base) + X @ θ

ここで:
    X: (n_customers, n_rates) のスパース行列（One-Hot）
    θ: (n_rates,) の対数レート係数
"""

from typing import Optional
import numpy as np
from numpy.typing import NDArray
from scipy import sparse
import pandas as pd

from .types import LogRateVector, PriceVector
from .rate_indexer import RateIndexer


class SparsePricingEngine:
    """
    スパース行列を用いた価格計算エンジン

    Parameters
    ----------
    base_price : float
        ベース価格
    """

    def __init__(self, base_price: float):
        self.base_price = base_price
        self.log_base_price = np.log(base_price)
        self._X: Optional[sparse.csr_matrix] = None
        self._n_customers: int = 0

    def fit(
        self,
        customers: pd.DataFrame,
        rate_indexer: RateIndexer,
    ) -> sparse.csr_matrix:
        """
        顧客データからスパース特徴量行列を構築

        Parameters
        ----------
        customers : pd.DataFrame
            顧客データ（因子列を含む）
        rate_indexer : RateIndexer
            レートインデックス管理

        Returns
        -------
        sparse.csr_matrix
            (n_customers, n_full_rates) のスパース行列
        """
        n_customers = len(customers)
        n_rates = rate_indexer.n_full

        # COO形式で構築
        rows = []
        cols = []
        data = []

        for idx_info in rate_indexer.indices:
            factor_name = idx_info.factor_name
            category = idx_info.category
            col_idx = idx_info.full_index

            if factor_name in customers.columns:
                # このカテゴリに属する顧客の行インデックス
                mask = customers[factor_name] == category
                matching_rows = np.where(mask)[0]

                rows.extend(matching_rows)
                cols.extend([col_idx] * len(matching_rows))
                data.extend([1.0] * len(matching_rows))

        self._X = sparse.csr_matrix(
            (data, (rows, cols)),
            shape=(n_customers, n_rates),
            dtype=np.float64,
        )
        self._n_customers = n_customers

        return self._X

    @property
    def X(self) -> sparse.csr_matrix:
        """スパース特徴量行列"""
        if self._X is None:
            raise RuntimeError("fit() must be called first")
        return self._X

    @property
    def n_customers(self) -> int:
        """顧客数"""
        return self._n_customers

    def calculate_log_prices(
        self,
        theta: LogRateVector,
    ) -> PriceVector:
        """
        対数価格を計算

        log(P) = log(P_base) + X @ θ

        Parameters
        ----------
        theta : LogRateVector
            対数レート係数 (n_full_rates,)

        Returns
        -------
        PriceVector
            対数価格 (n_customers,)
        """
        if self._X is None:
            raise RuntimeError("fit() must be called first")

        return self.log_base_price + self._X.dot(theta)

    def calculate_prices(
        self,
        theta: LogRateVector,
    ) -> PriceVector:
        """
        価格を計算

        P = exp(log(P_base) + X @ θ)

        Parameters
        ----------
        theta : LogRateVector
            対数レート係数 (n_full_rates,)

        Returns
        -------
        PriceVector
            価格 (n_customers,)
        """
        return np.exp(self.calculate_log_prices(theta))

    def validate_matrix(self) -> dict:
        """
        スパース行列の妥当性を検証

        Returns
        -------
        dict
            検証結果
        """
        if self._X is None:
            return {"valid": False, "error": "Matrix not fitted"}

        # 各行に少なくとも1つの非ゼロ要素があるか
        row_sums = np.array(self._X.sum(axis=1)).flatten()
        empty_rows = np.sum(row_sums == 0)

        # 密度（非ゼロ要素の割合）
        density = self._X.nnz / (self._X.shape[0] * self._X.shape[1])

        return {
            "valid": True,
            "shape": self._X.shape,
            "nnz": self._X.nnz,
            "density": density,
            "empty_rows": int(empty_rows),
            "memory_mb": self._X.data.nbytes / 1024 / 1024,
        }
