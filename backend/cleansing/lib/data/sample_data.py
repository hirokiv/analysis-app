"""
サンプルデータ生成
"""

import pandas as pd
import numpy as np
from typing import Tuple


def generate_sample_data(seed: int = 42) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    テスト用サンプルデータを生成

    シナリオ: ECサイトの年次ユーザー利用履歴
    - 2024年データ: きれいに整備されている（基準）
    - 2025年データ: 問題だらけ（ドリフト、汚れ）

    Returns:
        (df_2024_reference, df_2025_dirty)
    """
    np.random.seed(seed)

    # --- 1. 2024年データ (基準: Reference) ---
    rows_2024 = 1000
    data_2024 = {
        'user_id': range(1, rows_2024 + 1),
        'pref': np.random.choice(
            ['Tokyo', 'Osaka', 'Aichi', 'Fukuoka'],
            rows_2024,
            p=[0.4, 0.3, 0.2, 0.1]
        ),
        'device': np.random.choice(
            ['Desktop', 'Mobile', 'Tablet'],
            rows_2024,
            p=[0.5, 0.4, 0.1]
        ),
        'plan': np.random.choice(
            ['Free', 'Basic', 'Pro'],
            rows_2024,
            p=[0.6, 0.3, 0.1]
        ),
        'year': 2024
    }
    df_2024 = pd.DataFrame(data_2024)

    # --- 2. 2025年データ (今年: Current) ---
    rows_2025 = 1200
    data_2025 = {
        'user_id': range(rows_2024 + 1, rows_2024 + rows_2025 + 1),

        # 【問題1: ラベル定義の勝手な変更 + 新規出現】
        # 'Tokyo' -> 'Tokyo-to' に変化
        # 'Hokkaido' が新しく出現
        'pref': np.random.choice(
            ['Tokyo-to', 'Osaka', 'Aichi', 'Fukuoka', 'Hokkaido'],
            rows_2025,
            p=[0.35, 0.3, 0.2, 0.1, 0.05]
        ),

        # 【問題2: 表記ゆれ（ダーティデータ）】
        # 'Mobile' と 'sp' (Smartphone) が混在
        # 'Desktop' と 'PC' が混在
        'device': np.random.choice(
            ['Desktop', 'PC', 'Mobile', 'sp', 'Tablet'],
            rows_2025,
            p=[0.2, 0.2, 0.2, 0.3, 0.1]
        ),

        # 【問題3: 分布の大幅な変化 (Drift)】
        # Freeプランが減って、なぜかProプランが異常に増えている
        # 2024年: Free 60% -> 2025年: Free 10%
        'plan': np.random.choice(
            ['Free', 'Basic', 'Pro'],
            rows_2025,
            p=[0.1, 0.2, 0.7]
        ),

        'year': 2025
    }
    df_2025 = pd.DataFrame(data_2025)

    return df_2024, df_2025


def get_expected_issues() -> dict:
    """
    サンプルデータに含まれる期待される問題点

    Returns:
        検出すべき問題の説明
    """
    return {
        "pref": {
            "type": "label_change",
            "description": "ラベル定義の変更 + 新規出現",
            "new_labels": ["Tokyo-to", "Hokkaido"],
            "missing_labels": ["Tokyo"],
            "expected_mapping": {"Tokyo-to": "Tokyo"}
        },
        "device": {
            "type": "dirty_data",
            "description": "表記ゆれ（ダーティデータ）",
            "new_labels": ["sp", "PC"],
            "missing_labels": [],
            "expected_mapping": {"sp": "Mobile", "PC": "Desktop"}
        },
        "plan": {
            "type": "distribution_drift",
            "description": "分布の大幅な変化",
            "new_labels": [],
            "missing_labels": [],
            "distribution_change": {
                "Free": {"2024": 0.6, "2025": 0.1},
                "Pro": {"2024": 0.1, "2025": 0.7}
            }
        }
    }


def save_sample_data(
    output_dir: str = ".",
    prefix: str = "data"
) -> Tuple[str, str]:
    """
    サンプルデータをCSVとして保存

    Returns:
        (reference_path, dirty_path)
    """
    df_2024, df_2025 = generate_sample_data()

    ref_path = f"{output_dir}/{prefix}_2024_reference.csv"
    dirty_path = f"{output_dir}/{prefix}_2025_dirty.csv"

    df_2024.to_csv(ref_path, index=False)
    df_2025.to_csv(dirty_path, index=False)

    return ref_path, dirty_path
