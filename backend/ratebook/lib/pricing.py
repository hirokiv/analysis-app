"""
Pricing Engine - 価格計算ロジック

レートブックに基づく価格計算を行う。
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class RateFactor:
    """レートブックの因子（例：年齢区分、地域など）"""
    name: str
    categories: list[str]
    rates: dict[str, float]  # category -> rate coefficient

    def get_rate(self, category: str) -> float:
        """指定カテゴリのレート係数を取得"""
        return self.rates.get(category, 1.0)


@dataclass
class Ratebook:
    """レートブック（料率表）"""
    name: str
    base_price: float
    factors: list[RateFactor] = field(default_factory=list)
    version: int = 1

    def add_factor(self, factor: RateFactor):
        """因子を追加"""
        self.factors.append(factor)

    def get_factor(self, name: str) -> Optional[RateFactor]:
        """因子を名前で取得"""
        for f in self.factors:
            if f.name == name:
                return f
        return None

    def to_dict(self) -> dict:
        """辞書形式に変換"""
        return {
            "name": self.name,
            "base_price": self.base_price,
            "version": self.version,
            "factors": [
                {
                    "name": f.name,
                    "categories": f.categories,
                    "rates": f.rates,
                }
                for f in self.factors
            ]
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Ratebook":
        """辞書から復元"""
        rb = cls(
            name=data["name"],
            base_price=data["base_price"],
            version=data.get("version", 1),
        )
        for f_data in data.get("factors", []):
            rb.add_factor(RateFactor(
                name=f_data["name"],
                categories=f_data["categories"],
                rates=f_data["rates"],
            ))
        return rb


class PricingEngine:
    """
    価格計算エンジン

    レートブックと顧客属性に基づいて価格を計算する。

    価格計算式:
        P = P_base × ∏_j (r_j)^(x_ij)

    対数形式:
        log(P) = log(P_base) + Σ_j x_ij × log(r_j)
    """

    def __init__(self, ratebook: Ratebook):
        self.ratebook = ratebook

    def calculate_price(self, customer: dict) -> float:
        """
        顧客の価格を計算

        Parameters
        ----------
        customer : dict
            顧客属性（因子名 -> カテゴリ）

        Returns
        -------
        float
            計算された価格
        """
        price = self.ratebook.base_price

        for factor in self.ratebook.factors:
            if factor.name in customer:
                category = customer[factor.name]
                rate = factor.get_rate(category)
                price *= rate

        return price

    def calculate_prices_batch(self, customers: pd.DataFrame) -> pd.Series:
        """
        複数顧客の価格を一括計算

        Parameters
        ----------
        customers : pd.DataFrame
            顧客属性のDataFrame（列名 = 因子名）

        Returns
        -------
        pd.Series
            計算された価格
        """
        prices = pd.Series(
            self.ratebook.base_price,
            index=customers.index
        )

        for factor in self.ratebook.factors:
            if factor.name in customers.columns:
                # カテゴリをレート係数にマッピング
                rates = customers[factor.name].map(factor.rates).fillna(1.0)
                prices *= rates

        return prices

    def calculate_log_price(self, customer: dict) -> float:
        """
        対数価格を計算（最適化用）

        Parameters
        ----------
        customer : dict
            顧客属性

        Returns
        -------
        float
            log(価格)
        """
        log_price = np.log(self.ratebook.base_price)

        for factor in self.ratebook.factors:
            if factor.name in customer:
                category = customer[factor.name]
                rate = factor.get_rate(category)
                if rate > 0:
                    log_price += np.log(rate)

        return log_price

    def get_rate_vector(self) -> np.ndarray:
        """
        全レート係数をベクトルとして取得（最適化用）

        Returns
        -------
        np.ndarray
            レート係数のベクトル
        """
        rates = []
        for factor in self.ratebook.factors:
            for cat in factor.categories:
                rates.append(factor.rates.get(cat, 1.0))
        return np.array(rates)

    def set_rate_vector(self, rates: np.ndarray):
        """
        ベクトルからレート係数を設定（最適化用）

        Parameters
        ----------
        rates : np.ndarray
            レート係数のベクトル
        """
        idx = 0
        for factor in self.ratebook.factors:
            for cat in factor.categories:
                factor.rates[cat] = rates[idx]
                idx += 1

    def get_rate_names(self) -> list[str]:
        """
        レート係数の名前リストを取得

        Returns
        -------
        list[str]
            "因子名_カテゴリ" 形式の名前リスト
        """
        names = []
        for factor in self.ratebook.factors:
            for cat in factor.categories:
                names.append(f"{factor.name}_{cat}")
        return names

    def summary(self) -> pd.DataFrame:
        """
        レートブックのサマリーを取得

        Returns
        -------
        pd.DataFrame
            因子・カテゴリ・レート係数の一覧
        """
        rows = []
        for factor in self.ratebook.factors:
            for cat in factor.categories:
                rows.append({
                    "factor": factor.name,
                    "category": cat,
                    "rate": factor.rates.get(cat, 1.0),
                })
        return pd.DataFrame(rows)
