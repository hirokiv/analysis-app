"""
Ratebook Optimization - サンプルデータ生成

保険料率最適化のためのサンプルデータを生成する。
価格弾力性が明確に現れるようにデータを設計。
"""

import numpy as np
import pandas as pd
from typing import Tuple


def generate_insurance_sample_data(
    n_samples: int = 1000,
    seed: int = 42
) -> Tuple[pd.DataFrame, dict]:
    """
    保険料率最適化用のサンプルデータを生成

    Parameters
    ----------
    n_samples : int
        生成するサンプル数
    seed : int
        乱数シード

    Returns
    -------
    Tuple[pd.DataFrame, dict]
        (データフレーム, メタ情報)

    データ構造:
    - customer_id: 顧客ID
    - age_group: 年齢区分 (young/middle/senior)
    - region: 地域 (urban/suburban/rural)
    - vehicle_type: 車種 (compact/sedan/suv/luxury)
    - driving_history: 運転歴 (good/average/poor)
    - cost: 純保険料（コスト）
    - price: 提示価格
    - price_ratio: 価格比率（price / base_price, 1.0が基準）
    - conversion: 成約フラグ (0/1)
    """
    np.random.seed(seed)

    # カテゴリ定義と基礎リスク係数
    age_groups = ["young", "middle", "senior"]
    age_risk = {"young": 1.4, "middle": 1.0, "senior": 1.2}
    age_weights = [0.25, 0.50, 0.25]

    regions = ["urban", "suburban", "rural"]
    region_risk = {"urban": 1.3, "suburban": 1.0, "rural": 0.85}
    region_weights = [0.35, 0.45, 0.20]

    vehicle_types = ["compact", "sedan", "suv", "luxury"]
    vehicle_risk = {"compact": 0.9, "sedan": 1.0, "suv": 1.15, "luxury": 1.5}
    vehicle_weights = [0.30, 0.35, 0.25, 0.10]

    driving_history = ["good", "average", "poor"]
    driving_risk = {"good": 0.8, "average": 1.0, "poor": 1.4}
    driving_weights = [0.40, 0.45, 0.15]

    # 基準純保険料
    base_cost = 50000  # ¥50,000

    # データ生成
    data = []
    for i in range(n_samples):
        # カテゴリをサンプリング
        age = np.random.choice(age_groups, p=age_weights)
        region = np.random.choice(regions, p=region_weights)
        vehicle = np.random.choice(vehicle_types, p=vehicle_weights)
        driving = np.random.choice(driving_history, p=driving_weights)

        # 純保険料を計算（リスクベース）
        risk_factor = (
            age_risk[age] *
            region_risk[region] *
            vehicle_risk[vehicle] *
            driving_risk[driving]
        )
        noise = np.random.normal(1.0, 0.05)
        cost = base_cost * risk_factor * noise

        # 基準価格（純保険料 + 標準マージン25%）
        base_price = cost * 1.25

        # 実際の提示価格（基準価格の 0.8〜1.3倍でランダム）
        # これにより価格バリエーションを作る
        price_multiplier = np.random.uniform(0.8, 1.3)
        price = base_price * price_multiplier

        # price_ratio: 価格の相対値（1.0が基準、高いほど割高）
        price_ratio = price_multiplier

        # ===========================================
        # 成約確率の計算（価格弾力性モデル）
        # P(conversion) = sigmoid(β0 + β_price * price_ratio + カテゴリ効果)
        #
        # 設計意図:
        # - price_ratio = 1.0 で約50%の成約率
        # - price_ratio が0.1上がるごとに成約率が約5-10%下がる
        # - 係数 β_price ≈ -3.0 を想定
        # ===========================================

        # ベースのロジット値
        # price_ratio=1.05（中央値付近）で約50%の成約率を目指す
        base_logit = 3.5

        # 価格効果（明確な負の効果）
        # β_price = -3.5: price_ratio=1.0→-3.5, 全体で約50%成約率
        price_effect = -3.5 * price_ratio

        # カテゴリ効果（小さめに設定して価格効果を主役に）
        age_effect = {"young": 0.15, "middle": 0.0, "senior": -0.1}[age]
        region_effect = {"urban": 0.1, "suburban": 0.0, "rural": -0.05}[region]
        vehicle_effect = {"compact": 0.1, "sedan": 0.0, "suv": -0.05, "luxury": -0.15}[vehicle]
        driving_effect = {"good": 0.2, "average": 0.0, "poor": -0.15}[driving]

        logit = (
            base_logit
            + price_effect
            + age_effect
            + region_effect
            + vehicle_effect
            + driving_effect
        )

        # シグモイド変換
        conversion_prob = 1 / (1 + np.exp(-logit))

        # 成約をサンプリング
        conversion = np.random.binomial(1, conversion_prob)

        data.append({
            "customer_id": f"C{i+1:04d}",
            "age_group": age,
            "region": region,
            "vehicle_type": vehicle,
            "driving_history": driving,
            "cost": round(cost, 0),
            "price": round(price, 0),
            "price_ratio": round(price_ratio, 3),
            "conversion": conversion,
            "conversion_prob": round(conversion_prob, 3),  # デバッグ用
        })

    df = pd.DataFrame(data)

    # メタ情報
    meta = {
        "description": "保険料率最適化用サンプルデータ",
        "n_samples": n_samples,
        "base_cost": base_cost,
        "price_coefficient": -3.0,
        "factors": {
            "age_group": {
                "categories": age_groups,
                "risk_coefficients": age_risk,
            },
            "region": {
                "categories": regions,
                "risk_coefficients": region_risk,
            },
            "vehicle_type": {
                "categories": vehicle_types,
                "risk_coefficients": vehicle_risk,
            },
            "driving_history": {
                "categories": driving_history,
                "risk_coefficients": driving_risk,
            },
        },
        "target_column": "conversion",
        "price_column": "price_ratio",
        "cost_column": "cost",
    }

    return df, meta


def generate_simple_sample_data(n_samples: int = 1000, seed: int = 42) -> pd.DataFrame:
    """
    シンプルな成約予測用サンプルデータを生成

    Model Learning ページでそのまま使用できる形式。
    price_ratio を主要な価格変数として使用（明確な負の係数が得られる）

    列構造:
    - price_ratio: 価格比率（1.0が基準）← 特徴量として使用
    - age_group_*, region_*, etc: ダミー変数 ← 特徴量として使用
    - conversion: 目的変数
    - _price, _cost: 最適化計算用（先頭_で特徴量と区別）
    - _age_group, _region, etc: 元カテゴリ（Optimizer用、先頭_で区別）
    """
    df, _ = generate_insurance_sample_data(n_samples, seed)

    # 元カテゴリ列を保持（Optimizer用）
    df_result = df[["age_group", "region", "vehicle_type", "driving_history"]].copy()
    df_result = df_result.rename(columns={
        "age_group": "_age_group",
        "region": "_region",
        "vehicle_type": "_vehicle_type",
        "driving_history": "_driving_history",
    })

    # ダミー変数化（Model Learning用）
    df_encoded = pd.get_dummies(
        df,
        columns=["age_group", "region", "vehicle_type", "driving_history"],
        drop_first=True,
    )

    # 特徴量列を取得
    feature_cols = ["price_ratio"] + [
        c for c in df_encoded.columns
        if c.startswith(("age_group_", "region_", "vehicle_type_", "driving_history_"))
    ]

    # 結果を結合
    df_result["price_ratio"] = df_encoded["price_ratio"]
    for col in feature_cols:
        if col != "price_ratio":
            df_result[col] = df_encoded[col]

    df_result["conversion"] = df_encoded["conversion"]
    df_result["_price"] = df["price"]
    df_result["_cost"] = df["cost"]

    # 列の順序を整理
    # 特徴量: price_ratio, ダミー変数
    # 目的変数: conversion
    # 参照用: _で始まる列
    ordered_cols = feature_cols + ["conversion", "_price", "_cost", "_age_group", "_region", "_vehicle_type", "_driving_history"]
    df_result = df_result[ordered_cols]

    return df_result


def get_sample_ratebook() -> dict:
    """
    サンプルレートブックを取得

    Returns
    -------
    dict
        レートブック定義（Ratebook.from_dict()で読み込み可能）
    """
    return {
        "name": "Sample Insurance Ratebook",
        "base_price": 60000,
        "version": 1,
        "factors": [
            {
                "name": "age_group",
                "categories": ["young", "middle", "senior"],
                "rates": {"young": 1.35, "middle": 1.00, "senior": 1.15},
            },
            {
                "name": "region",
                "categories": ["urban", "suburban", "rural"],
                "rates": {"urban": 1.25, "suburban": 1.00, "rural": 0.90},
            },
            {
                "name": "vehicle_type",
                "categories": ["compact", "sedan", "suv", "luxury"],
                "rates": {"compact": 0.90, "sedan": 1.00, "suv": 1.10, "luxury": 1.40},
            },
            {
                "name": "driving_history",
                "categories": ["good", "average", "poor"],
                "rates": {"good": 0.85, "average": 1.00, "poor": 1.30},
            },
        ],
    }
