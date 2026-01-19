"""
Demand Model - 需要モデル（ロジスティック回帰ベース）

既存のMLデモアプリで学習したロジスティック回帰モデルを
需要予測（成約確率予測）に活用する。
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import Optional


@dataclass
class ElasticityResult:
    """弾力性分析結果"""
    price_coefficient: float
    elasticity_at_mean: float
    sensitivity_table: pd.DataFrame


class DemandModel:
    """
    需要モデル

    ロジスティック回帰モデルをラップし、価格弾力性の分析と
    成約確率の予測を行う。

    Parameters
    ----------
    model : object
        scikit-learn互換のロジスティック回帰モデル
    feature_names : list[str]
        特徴量名のリスト
    price_feature : str, optional
        価格を表す特徴量名（デフォルト: "price"）
    """

    def __init__(
        self,
        model,
        feature_names: list[str],
        price_feature: str = "price"
    ):
        self.model = model
        self.feature_names = feature_names
        self.price_feature = price_feature
        self._coefficients = None
        self._intercept = None

        # 係数を抽出
        self._extract_coefficients()

    def _extract_coefficients(self):
        """モデルから係数を抽出"""
        if hasattr(self.model, "coef_"):
            coef = self.model.coef_
            if coef.ndim > 1:
                coef = coef[0]
            self._coefficients = dict(zip(self.feature_names, coef))
            self._intercept = self.model.intercept_
            if hasattr(self._intercept, "__len__"):
                self._intercept = self._intercept[0]

    @property
    def coefficients(self) -> dict:
        """係数を取得"""
        return self._coefficients

    @property
    def intercept(self) -> float:
        """切片を取得"""
        return self._intercept

    @property
    def price_coefficient(self) -> Optional[float]:
        """価格係数（弾力性の基礎）を取得"""
        if self._coefficients and self.price_feature in self._coefficients:
            return self._coefficients[self.price_feature]
        return None

    def predict_conversion(self, X: np.ndarray) -> np.ndarray:
        """
        成約確率を予測

        Parameters
        ----------
        X : np.ndarray
            特徴量行列 (n_samples, n_features)

        Returns
        -------
        np.ndarray
            成約確率 (n_samples,)
        """
        if hasattr(self.model, "predict_proba"):
            proba = self.model.predict_proba(X)
            # クラス1の確率を返す
            return proba[:, 1] if proba.ndim > 1 else proba
        else:
            # predict_proba がない場合は decision_function を使用
            logit = self.model.decision_function(X)
            return 1 / (1 + np.exp(-logit))

    def calculate_elasticity(
        self,
        X_mean: np.ndarray,
        price_index: int = None
    ) -> float:
        """
        平均点での価格弾力性を計算

        弾力性 = β_price × P × (1 - P)

        ここで P は平均点での成約確率

        Parameters
        ----------
        X_mean : np.ndarray
            平均特徴量ベクトル
        price_index : int, optional
            価格特徴量のインデックス

        Returns
        -------
        float
            価格弾力性
        """
        if price_index is None:
            if self.price_feature in self.feature_names:
                price_index = self.feature_names.index(self.price_feature)
            else:
                return 0.0

        # 平均点での成約確率
        P = self.predict_conversion(X_mean.reshape(1, -1))[0]

        # β_price
        beta_price = self.price_coefficient or 0.0

        # 価格レベル
        price_level = X_mean[price_index]

        # 弾力性 = β × P × (1-P) × price
        # ※ 対数価格の場合は β × P × (1-P)
        elasticity = beta_price * P * (1 - P) * price_level

        return elasticity

    def sensitivity_analysis(
        self,
        X_base: np.ndarray,
        price_multipliers: np.ndarray = None,
        price_index: int = None
    ) -> pd.DataFrame:
        """
        価格感度分析を実行

        Parameters
        ----------
        X_base : np.ndarray
            基準となる特徴量ベクトル
        price_multipliers : np.ndarray, optional
            価格倍率の配列（デフォルト: 0.8〜1.2）
        price_index : int, optional
            価格特徴量のインデックス

        Returns
        -------
        pd.DataFrame
            感度分析結果
        """
        if price_multipliers is None:
            price_multipliers = np.linspace(0.7, 1.3, 13)

        if price_index is None:
            if self.price_feature in self.feature_names:
                price_index = self.feature_names.index(self.price_feature)
            else:
                raise ValueError(f"Price feature '{self.price_feature}' not found")

        base_price = X_base[price_index]
        base_conversion = self.predict_conversion(X_base.reshape(1, -1))[0]

        results = []
        for mult in price_multipliers:
            X_mod = X_base.copy()
            X_mod[price_index] = base_price * mult
            conversion = self.predict_conversion(X_mod.reshape(1, -1))[0]

            results.append({
                "price_multiplier": mult,
                "price": base_price * mult,
                "conversion_rate": conversion,
                "conversion_change_pct": (conversion - base_conversion) / base_conversion * 100,
            })

        return pd.DataFrame(results)

    def analyze_elasticity(
        self,
        X_mean: np.ndarray,
        price_index: int = None
    ) -> ElasticityResult:
        """
        弾力性の総合分析

        Parameters
        ----------
        X_mean : np.ndarray
            平均特徴量ベクトル
        price_index : int, optional
            価格特徴量のインデックス

        Returns
        -------
        ElasticityResult
            弾力性分析結果
        """
        elasticity = self.calculate_elasticity(X_mean, price_index)
        sensitivity_df = self.sensitivity_analysis(X_mean, price_index=price_index)

        return ElasticityResult(
            price_coefficient=self.price_coefficient or 0.0,
            elasticity_at_mean=elasticity,
            sensitivity_table=sensitivity_df,
        )
