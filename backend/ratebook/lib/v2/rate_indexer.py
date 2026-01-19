"""
レートインデックス管理 - 基準カテゴリの固定と最適化変数のマッピング

各因子の基準カテゴリを θ = 0 (r = 1.0) として固定し、
多重共線性を排除して識別可能性を確保する。
"""

from dataclasses import dataclass
from typing import Optional
import numpy as np
from numpy.typing import NDArray

from .types import LogRateVector, RateVector


@dataclass
class RateIndex:
    """レート係数のインデックス情報"""

    factor_name: str  # 因子名（例: "age"）
    category: str  # カテゴリ名（例: "young"）
    is_reference: bool  # 基準カテゴリか
    full_index: int  # 全係数でのインデックス
    opt_index: Optional[int]  # 最適化変数でのインデックス（基準はNone）


class RateIndexer:
    """
    レート係数のインデックス管理

    基準カテゴリを除外した最適化変数と、
    全係数のマッピングを管理する。

    Parameters
    ----------
    factors : list[dict]
        因子情報のリスト [{"name": str, "categories": list[str], "rates": dict}]
    reference_strategy : str
        基準カテゴリの選択方法
        - "first": 最初のカテゴリ（デフォルト）
        - "rate_one": rate=1.0のカテゴリ
    """

    def __init__(
        self,
        factors: list[dict],
        reference_strategy: str = "first",
    ):
        self.factors = factors
        self.reference_strategy = reference_strategy
        self._build_index()

    def _build_index(self):
        """インデックスを構築"""
        self.indices: list[RateIndex] = []
        self.opt_to_full: list[int] = []  # opt_index -> full_index
        self.full_to_opt: dict[int, Optional[int]] = {}  # full_index -> opt_index

        full_idx = 0
        opt_idx = 0

        for factor in self.factors:
            factor_name = factor["name"]
            categories = factor["categories"]
            rates = factor.get("rates", {})

            # 基準カテゴリの決定
            if self.reference_strategy == "rate_one":
                # rate=1.0のカテゴリを基準とする
                ref_cat = None
                for cat in categories:
                    if abs(rates.get(cat, 1.0) - 1.0) < 1e-10:
                        ref_cat = cat
                        break
                if ref_cat is None:
                    ref_cat = categories[0]
            else:
                # デフォルト: 最初のカテゴリ
                ref_cat = categories[0]

            for cat in categories:
                is_ref = (cat == ref_cat)

                self.indices.append(
                    RateIndex(
                        factor_name=factor_name,
                        category=cat,
                        is_reference=is_ref,
                        full_index=full_idx,
                        opt_index=None if is_ref else opt_idx,
                    )
                )

                self.full_to_opt[full_idx] = None if is_ref else opt_idx

                if not is_ref:
                    self.opt_to_full.append(full_idx)
                    opt_idx += 1

                full_idx += 1

        self.n_full = full_idx
        self.n_opt = opt_idx

    def opt_to_full_rates(
        self,
        theta_opt: LogRateVector,
    ) -> LogRateVector:
        """
        最適化変数から全レート係数（対数空間）を復元

        基準カテゴリは θ = 0 (r = 1.0)

        Parameters
        ----------
        theta_opt : LogRateVector
            最適化変数 (n_opt,)

        Returns
        -------
        LogRateVector
            全レート係数 (n_full,)
        """
        theta_full = np.zeros(self.n_full, dtype=np.float64)
        for i, full_idx in enumerate(self.opt_to_full):
            theta_full[full_idx] = theta_opt[i]
        return theta_full

    def full_to_opt_rates(
        self,
        theta_full: LogRateVector,
    ) -> LogRateVector:
        """
        全レート係数から最適化変数を抽出

        Parameters
        ----------
        theta_full : LogRateVector
            全レート係数 (n_full,)

        Returns
        -------
        LogRateVector
            最適化変数 (n_opt,)
        """
        return theta_full[self.opt_to_full].copy()

    def rates_to_log(self, rates: RateVector) -> LogRateVector:
        """レート係数を対数空間に変換"""
        return np.log(np.maximum(rates, 1e-10))

    def log_to_rates(self, log_rates: LogRateVector) -> RateVector:
        """対数空間からレート係数に変換"""
        return np.exp(log_rates)

    def get_initial_theta_opt(self, rates: RateVector) -> LogRateVector:
        """
        初期レート係数から最適化変数の初期値を取得

        Parameters
        ----------
        rates : RateVector
            全レート係数 (n_full,)

        Returns
        -------
        LogRateVector
            最適化変数の初期値 (n_opt,)
        """
        theta_full = self.rates_to_log(rates)
        return self.full_to_opt_rates(theta_full)

    def get_bounds(
        self,
        initial_rates: RateVector,
        limit: float = 0.2,
    ) -> tuple[LogRateVector, LogRateVector]:
        """
        対数空間での境界制約を計算

        r_lower = r_init * (1 - limit)
        r_upper = r_init * (1 + limit)

        対数空間:
        θ_lower = log(r_lower)
        θ_upper = log(r_upper)

        Parameters
        ----------
        initial_rates : RateVector
            初期レート係数 (n_full,)
        limit : float
            変動幅（例: 0.2 = ±20%）

        Returns
        -------
        tuple[LogRateVector, LogRateVector]
            (下限, 上限) の対数空間での境界（最適化変数のみ）
        """
        # 全係数での境界
        r_lower = np.maximum(initial_rates * (1 - limit), 1e-6)
        r_upper = initial_rates * (1 + limit)

        theta_lower_full = np.log(r_lower)
        theta_upper_full = np.log(r_upper)

        # 最適化変数のみを抽出
        theta_lower_opt = self.full_to_opt_rates(theta_lower_full)
        theta_upper_opt = self.full_to_opt_rates(theta_upper_full)

        return theta_lower_opt, theta_upper_opt

    @property
    def reference_indices(self) -> list[int]:
        """基準カテゴリのインデックス"""
        return [idx.full_index for idx in self.indices if idx.is_reference]

    @property
    def optimization_indices(self) -> list[int]:
        """最適化対象のインデックス"""
        return self.opt_to_full

    @property
    def rate_names(self) -> list[str]:
        """全レート係数の名前リスト"""
        return [f"{idx.factor_name}_{idx.category}" for idx in self.indices]

    @property
    def opt_rate_names(self) -> list[str]:
        """最適化対象のレート係数名リスト"""
        return [
            f"{idx.factor_name}_{idx.category}"
            for idx in self.indices
            if not idx.is_reference
        ]

    def describe(self) -> str:
        """インデックス情報の説明を返す"""
        lines = [
            f"RateIndexer: {self.n_full} rates ({self.n_opt} optimized)",
            "",
        ]
        for idx in self.indices:
            ref_mark = " [REF]" if idx.is_reference else ""
            opt_mark = f" -> opt[{idx.opt_index}]" if idx.opt_index is not None else ""
            lines.append(
                f"  [{idx.full_index}] {idx.factor_name}_{idx.category}{ref_mark}{opt_mark}"
            )
        return "\n".join(lines)
