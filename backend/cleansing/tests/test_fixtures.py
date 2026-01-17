"""
3年分の検証用データと期待結果の定義

シナリオ: ECサイトの年次ユーザー利用履歴
- 2023年: 基準データ（きれいなデータ）
- 2024年: 軽微な変化（ラベルの一部変更）
- 2025年: 大幅な変化（ドリフト、表記ゆれ、新規ラベル）
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple
from dataclasses import dataclass


@dataclass
class ExpectedDriftResult:
    """期待されるドリフト検出結果"""
    column: str
    new_labels: List[str]
    missing_labels: List[str]
    similar_pairs: List[Tuple[str, str]]  # (new_label, expected_match)
    expected_psi_range: Tuple[float, float]  # (min, max)
    expected_alert_level: str  # "info", "warning", "critical"


@dataclass
class ExpectedTransformResult:
    """期待される変換結果"""
    action: str
    column: str
    params: Dict
    expected_affected_rows: int
    expected_output_values: Dict[str, int]  # value: count


def generate_3year_test_data(seed: int = 42) -> Dict[int, pd.DataFrame]:
    """
    3年分のテストデータを生成

    Returns:
        {year: DataFrame}
    """
    np.random.seed(seed)

    datasets = {}

    # ========================================
    # 2023年: 基準データ（きれいなデータ）
    # ========================================
    rows_2023 = 1000
    datasets[2023] = pd.DataFrame({
        'user_id': range(1, rows_2023 + 1),
        'pref': np.random.choice(
            ['Tokyo', 'Osaka', 'Aichi', 'Fukuoka'],
            rows_2023,
            p=[0.40, 0.30, 0.20, 0.10]
        ),
        'device': np.random.choice(
            ['Desktop', 'Mobile', 'Tablet'],
            rows_2023,
            p=[0.50, 0.40, 0.10]
        ),
        'plan': np.random.choice(
            ['Free', 'Basic', 'Pro'],
            rows_2023,
            p=[0.60, 0.30, 0.10]
        ),
        'age': np.random.randint(18, 70, rows_2023),
        'year': 2023
    })

    # ========================================
    # 2024年: 軽微な変化
    # - prefに新地域'Nagoya'追加（Aichiから分離）
    # - deviceの分布が少し変化
    # ========================================
    rows_2024 = 1100
    datasets[2024] = pd.DataFrame({
        'user_id': range(rows_2023 + 1, rows_2023 + rows_2024 + 1),
        'pref': np.random.choice(
            ['Tokyo', 'Osaka', 'Aichi', 'Fukuoka', 'Nagoya'],
            rows_2024,
            p=[0.38, 0.28, 0.15, 0.10, 0.09]
        ),
        'device': np.random.choice(
            ['Desktop', 'Mobile', 'Tablet'],
            rows_2024,
            p=[0.45, 0.45, 0.10]  # Mobileが少し増加
        ),
        'plan': np.random.choice(
            ['Free', 'Basic', 'Pro'],
            rows_2024,
            p=[0.55, 0.32, 0.13]  # わずかな変化
        ),
        'age': np.random.randint(18, 70, rows_2024),
        'year': 2024
    })

    # ========================================
    # 2025年: 大幅な変化（問題だらけ）
    # - prefの'Tokyo'が'Tokyo-to'に変更、'Hokkaido'新規追加
    # - deviceに表記ゆれ（'sp', 'PC'）
    # - planの分布が大幅変化（Proが急増）
    # - ageに欠損値追加
    # ========================================
    rows_2025 = 1200
    age_values = np.random.randint(18, 70, rows_2025).astype(float)
    # 5%を欠損に
    null_indices = np.random.choice(rows_2025, int(rows_2025 * 0.05), replace=False)
    age_values[null_indices] = np.nan

    datasets[2025] = pd.DataFrame({
        'user_id': range(rows_2023 + rows_2024 + 1, rows_2023 + rows_2024 + rows_2025 + 1),
        'pref': np.random.choice(
            ['Tokyo-to', 'Osaka', 'Aichi', 'Fukuoka', 'Hokkaido'],
            rows_2025,
            p=[0.35, 0.30, 0.18, 0.10, 0.07]
        ),
        'device': np.random.choice(
            ['Desktop', 'PC', 'Mobile', 'sp', 'Tablet'],
            rows_2025,
            p=[0.20, 0.20, 0.20, 0.30, 0.10]
        ),
        'plan': np.random.choice(
            ['Free', 'Basic', 'Pro'],
            rows_2025,
            p=[0.10, 0.20, 0.70]  # 大幅変化
        ),
        'age': age_values,
        'year': 2025
    })

    return datasets


def get_expected_drift_results_2023_vs_2024() -> List[ExpectedDriftResult]:
    """2023年 vs 2024年の期待結果"""
    return [
        ExpectedDriftResult(
            column="pref",
            new_labels=["Nagoya"],
            missing_labels=[],
            similar_pairs=[],
            expected_psi_range=(0.1, 1.0),  # 新規ラベル追加でPSIが上がる
            expected_alert_level="critical"  # 新規ラベル + PSI高
        ),
        ExpectedDriftResult(
            column="device",
            new_labels=[],
            missing_labels=[],
            similar_pairs=[],
            expected_psi_range=(0.0, 0.05),
            expected_alert_level="info"
        ),
        ExpectedDriftResult(
            column="plan",
            new_labels=[],
            missing_labels=[],
            similar_pairs=[],
            expected_psi_range=(0.0, 0.05),
            expected_alert_level="info"
        ),
    ]


def get_expected_drift_results_2023_vs_2025() -> List[ExpectedDriftResult]:
    """2023年 vs 2025年の期待結果（メインテスト）"""
    return [
        ExpectedDriftResult(
            column="pref",
            new_labels=["Tokyo-to", "Hokkaido"],
            missing_labels=["Tokyo"],
            similar_pairs=[("Tokyo-to", "Tokyo")],
            expected_psi_range=(1.0, 10.0),  # ラベル消失/追加でPSIが高くなる
            expected_alert_level="critical"  # 新規・消失ラベル + 高PSI
        ),
        ExpectedDriftResult(
            column="device",
            new_labels=["sp", "PC"],
            missing_labels=[],
            similar_pairs=[],  # sp/PCは類似度低い
            expected_psi_range=(0.5, 5.0),  # 新規ラベル追加
            expected_alert_level="critical"  # PSI >= 0.25
        ),
        ExpectedDriftResult(
            column="plan",
            new_labels=[],
            missing_labels=[],
            similar_pairs=[],
            expected_psi_range=(0.5, 3.0),  # 大幅変化
            expected_alert_level="critical"
        ),
    ]


def get_expected_transform_results() -> List[ExpectedTransformResult]:
    """期待される変換結果（2025年データに対して）"""
    # 注: expected_affected_rowsは確率的なので概算値
    return [
        # pref: Tokyo-to → Tokyo
        ExpectedTransformResult(
            action="replace",
            column="pref",
            params={"old": "Tokyo-to", "new": "Tokyo"},
            expected_affected_rows=420,  # 約35%の1200行
            expected_output_values={"Tokyo": 420, "Osaka": 360}
        ),
        # device: sp → Mobile
        ExpectedTransformResult(
            action="replace",
            column="pref",
            params={"old": "sp", "new": "Mobile"},
            expected_affected_rows=360,  # 約30%
            expected_output_values={"Mobile": 600}  # 20% + 30%
        ),
        # device: PC → Desktop
        ExpectedTransformResult(
            action="replace",
            column="device",
            params={"old": "PC", "new": "Desktop"},
            expected_affected_rows=240,  # 約20%
            expected_output_values={"Desktop": 480}  # 20% + 20%
        ),
        # age: 欠損埋め（中央値）
        ExpectedTransformResult(
            action="fillna",
            column="age",
            params={"method": "median"},
            expected_affected_rows=60,  # 約5%
            expected_output_values={}
        ),
    ]


def get_expected_mappings() -> Dict[str, Dict[str, str]]:
    """期待されるマッピング（2023年基準で2025年をクレンジング）"""
    return {
        "pref": {
            "Tokyo-to": "Tokyo",
        },
        "device": {
            "sp": "Mobile",
            "PC": "Desktop",
        }
    }


def get_full_cleansing_recipe() -> List[Dict]:
    """完全なクレンジングレシピ（2025年データ用）"""
    return [
        {
            "id": 1,
            "action": "replace",
            "column": "pref",
            "params": {"old": "Tokyo-to", "new": "Tokyo"}
        },
        {
            "id": 2,
            "action": "apply_mapping",
            "column": "device",
            "params": {
                "mappings": {
                    "sp": "Mobile",
                    "PC": "Desktop"
                }
            }
        },
        {
            "id": 3,
            "action": "fillna",
            "column": "age",
            "params": {"method": "median"}
        }
    ]


def get_expected_cleansed_data_stats() -> Dict:
    """クレンジング後の期待される統計"""
    return {
        "pref": {
            "unique_values": ["Tokyo", "Osaka", "Aichi", "Fukuoka", "Hokkaido"],
            "no_longer_present": ["Tokyo-to"]
        },
        "device": {
            "unique_values": ["Desktop", "Mobile", "Tablet"],
            "no_longer_present": ["sp", "PC"]
        },
        "age": {
            "null_count": 0
        }
    }
