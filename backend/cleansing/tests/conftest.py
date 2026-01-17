"""
pytest設定とフィクスチャ

8ケースのテストデータ生成:
- Case 1: Label Chaos (新規ラベル・表記ゆれ)
- Case 2: Silent Drift (PSI分布変化)
- Case 3: Cardinality Explosion (カーディナリティ爆発)
- Case 4: Type/Null Corruption (型・欠損値異常)
- Case 5: Logic Error (ビジネスルール違反)
- Case 6: Whitespace Issues (不可視文字・空白)
- Case 7: PII Leakage (個人情報混入)
- Case 8: Date Format Inconsistency (日付フォーマット混在)
"""

import pytest
import pandas as pd
import numpy as np
import sys
from pathlib import Path
from typing import Tuple, Dict, Any

# パス追加
sys.path.insert(0, str(Path(__file__).parent.parent.parent))


# ============================================
# 基本フィクスチャ
# ============================================

@pytest.fixture
def sample_df():
    """基本的なサンプルDataFrame"""
    return pd.DataFrame({
        "id": [1, 2, 3, 4, 5],
        "category": ["A", "B", "A", "C", "B"],
        "value": [10.0, 20.0, None, 40.0, 50.0],
        "text": ["  hello  ", "world", " foo ", "bar", "  baz"]
    })


@pytest.fixture
def dirty_df():
    """汚いデータ（問題あり）"""
    return pd.DataFrame({
        "id": range(1, 101),
        "pref": ["Tokyo-to"] * 40 + ["Osaka"] * 30 + ["Aichi"] * 20 + ["Hokkaido"] * 10,
        "device": ["sp"] * 30 + ["PC"] * 20 + ["Mobile"] * 25 + ["Desktop"] * 15 + ["Tablet"] * 10,
        "plan": ["Pro"] * 70 + ["Basic"] * 20 + ["Free"] * 10,
    })


@pytest.fixture
def clean_df():
    """きれいなデータ（基準）"""
    return pd.DataFrame({
        "id": range(1, 101),
        "pref": ["Tokyo"] * 40 + ["Osaka"] * 30 + ["Aichi"] * 20 + ["Fukuoka"] * 10,
        "device": ["Desktop"] * 50 + ["Mobile"] * 40 + ["Tablet"] * 10,
        "plan": ["Free"] * 60 + ["Basic"] * 30 + ["Pro"] * 10,
    })


@pytest.fixture
def three_year_data():
    """3年分のテストデータ"""
    from cleansing.tests.test_fixtures import generate_3year_test_data
    return generate_3year_test_data()


# ============================================
# 8ケースデータ生成器
# ============================================

def generate_case1_label_chaos(seed: int = 42) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Case 1: Label Chaos - 新規ラベル・表記ゆれ

    問題:
    - 未知のラベル追加 ("Unknown", "Other")
    - 表記ゆれ ("Elec" vs "Electronics", "ELECTRONICS")
    - 大文字小文字の揺れ
    """
    np.random.seed(seed)
    n = 500

    # 基準データ: きれいなカテゴリ
    df_ref = pd.DataFrame({
        "id": range(1, n + 1),
        "category": np.random.choice(
            ["Electronics", "Clothing", "Food", "Books"],
            n, p=[0.3, 0.3, 0.25, 0.15]
        ),
        "region": np.random.choice(
            ["Tokyo", "Osaka", "Nagoya", "Fukuoka"],
            n, p=[0.4, 0.3, 0.2, 0.1]
        ),
    })

    # 現行データ: 表記ゆれ・新規ラベル混入
    df_cur = pd.DataFrame({
        "id": range(n + 1, 2 * n + 1),
        "category": np.random.choice(
            ["Electronics", "Elec", "ELECTRONICS", "Clothing", "Food", "Books", "Unknown", "Other"],
            n, p=[0.15, 0.10, 0.05, 0.25, 0.20, 0.10, 0.10, 0.05]
        ),
        "region": np.random.choice(
            ["Tokyo", "tokyo", "TOKYO", "Osaka", "Nagoya", "Fukuoka", "Sapporo"],
            n, p=[0.20, 0.10, 0.05, 0.25, 0.15, 0.10, 0.15]
        ),
    })

    return df_ref, df_cur


def generate_case2_silent_drift(seed: int = 42) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Case 2: Silent Drift - PSI分布変化

    問題:
    - ラベル自体は同じだが、分布が大幅に変化
    - PSI > 0.25 となる変化
    """
    np.random.seed(seed)
    n = 1000

    # 基準データ: 標準的な分布
    df_ref = pd.DataFrame({
        "id": range(1, n + 1),
        "user_segment": np.random.choice(
            ["Free", "Basic", "Premium", "Enterprise"],
            n, p=[0.50, 0.30, 0.15, 0.05]
        ),
        "device_type": np.random.choice(
            ["Mobile", "Desktop", "Tablet"],
            n, p=[0.40, 0.45, 0.15]
        ),
    })

    # 現行データ: 分布が大幅変化（Premiumが急増）
    df_cur = pd.DataFrame({
        "id": range(n + 1, 2 * n + 1),
        "user_segment": np.random.choice(
            ["Free", "Basic", "Premium", "Enterprise"],
            n, p=[0.15, 0.20, 0.50, 0.15]  # Premium 15% → 50%
        ),
        "device_type": np.random.choice(
            ["Mobile", "Desktop", "Tablet"],
            n, p=[0.70, 0.20, 0.10]  # Mobile急増
        ),
    })

    return df_ref, df_cur


def generate_case3_cardinality_explosion(seed: int = 42) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Case 3: Cardinality Explosion - カーディナリティ爆発

    問題:
    - 本来少数のカテゴリが、大量のユニーク値に爆発
    - フリーテキスト化されたカテゴリ列
    """
    np.random.seed(seed)
    n = 500

    # 基準データ: 適度なカーディナリティ
    df_ref = pd.DataFrame({
        "id": range(1, n + 1),
        "location": np.random.choice(
            ["Tokyo", "Osaka", "Nagoya", "Fukuoka", "Sapporo"],
            n
        ),
        "product_code": np.random.choice(
            [f"PROD_{i:03d}" for i in range(1, 21)],  # 20種類
            n
        ),
    })

    # 現行データ: カーディナリティ爆発
    # locationがフリーテキスト化
    locations = [f"Location_{i}" for i in range(1, 201)]  # 200種類に爆発
    df_cur = pd.DataFrame({
        "id": range(n + 1, 2 * n + 1),
        "location": np.random.choice(locations, n),
        "product_code": np.random.choice(
            [f"PROD_{i:05d}" for i in range(1, 501)],  # 500種類に爆発
            n
        ),
    })

    return df_ref, df_cur


def generate_case4_type_null_corruption(seed: int = 42) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Case 4: Type/Null Corruption - 型・欠損値異常

    問題:
    - 数値列に文字列混入
    - 突然のNULL率急増
    - 型変化
    """
    np.random.seed(seed)
    n = 500

    # 基準データ: きれいな型
    df_ref = pd.DataFrame({
        "id": range(1, n + 1),
        "price": np.random.uniform(100, 10000, n).round(2),
        "quantity": np.random.randint(1, 100, n),
        "score": np.random.uniform(0, 100, n).round(1),
    })
    # 基準データのNULL率: 2%
    null_idx = np.random.choice(n, int(n * 0.02), replace=False)
    df_ref.loc[null_idx, "price"] = np.nan

    # 現行データ: 型汚染・NULL急増
    prices = np.random.uniform(100, 10000, n).round(2).astype(str).tolist()
    # 文字列混入
    for i in np.random.choice(n, int(n * 0.10), replace=False):
        prices[i] = np.random.choice(["N/A", "TBD", "-", "null", ""])

    quantities = np.random.randint(1, 100, n).astype(float)
    # NULL急増 (30%)
    null_idx = np.random.choice(n, int(n * 0.30), replace=False)
    quantities[null_idx] = np.nan

    df_cur = pd.DataFrame({
        "id": range(n + 1, 2 * n + 1),
        "price": prices,  # 文字列混入
        "quantity": quantities,  # NULL急増
        "score": np.random.uniform(0, 100, n).round(1),
    })

    return df_ref, df_cur


def generate_case5_logic_error(seed: int = 42) -> pd.DataFrame:
    """
    Case 5: Logic Error - ビジネスルール違反

    問題:
    - age < 0 や age > 150
    - 開始日 > 終了日
    - 矛盾する値の組み合わせ
    """
    np.random.seed(seed)
    n = 500

    ages = np.random.randint(18, 65, n).tolist()
    # 異常値を注入
    for i in np.random.choice(n, 20, replace=False):
        ages[i] = np.random.choice([-5, -1, 0, 151, 200, 999])

    start_dates = pd.date_range("2023-01-01", periods=n, freq="D")
    end_dates = start_dates + pd.to_timedelta(np.random.randint(1, 30, n), unit="D")

    # 開始日 > 終了日 の異常を注入
    swap_idx = np.random.choice(n, 15, replace=False)
    for i in swap_idx:
        start_dates_list = start_dates.tolist()
        end_dates_list = end_dates.tolist()
        start_dates_list[i], end_dates_list[i] = end_dates_list[i], start_dates_list[i]
        start_dates = pd.DatetimeIndex(start_dates_list)
        end_dates = pd.DatetimeIndex(end_dates_list)

    df = pd.DataFrame({
        "id": range(1, n + 1),
        "age": ages,
        "start_date": start_dates,
        "end_date": end_dates,
        "status": np.random.choice(["active", "inactive", "pending"], n),
    })

    return df


def generate_case6_whitespace_issues(seed: int = 42) -> pd.DataFrame:
    """
    Case 6: Whitespace Issues - 不可視文字・空白

    問題:
    - 先頭・末尾の空白
    - 全角スペース
    - タブ・改行文字
    - 不可視Unicode文字
    """
    np.random.seed(seed)
    n = 200

    # 問題のある文字列パターン
    name_patterns = [
        "  John  ",          # 前後空白
        "Jane",              # 正常
        "\tMike\t",          # タブ
        "Sarah\n",           # 改行
        "　Bob　",           # 全角スペース
        "Alice ",            # 末尾空白
        " Charlie",          # 先頭空白
        "David\u200B",       # Zero-width space
        "\u00A0Emma\u00A0",  # Non-breaking space
        "Frank",             # 正常
    ]

    category_patterns = [
        "Electronics ",
        " Electronics",
        "Electronics",
        "Clothing\t",
        "  Food  ",
        "Books",
        "　Toys　",
    ]

    df = pd.DataFrame({
        "id": range(1, n + 1),
        "name": np.random.choice(name_patterns, n),
        "category": np.random.choice(category_patterns, n),
        "email": [f"user{i}@example.com " if i % 3 == 0 else f"user{i}@example.com" for i in range(1, n + 1)],
    })

    return df


def generate_case7_pii_leakage(seed: int = 42) -> pd.DataFrame:
    """
    Case 7: PII Leakage - 個人情報混入

    問題:
    - 電話番号
    - メールアドレス
    - クレジットカード番号
    - マイナンバー風の番号
    """
    np.random.seed(seed)
    n = 300

    # メモ欄に個人情報が混入
    notes = []
    for i in range(n):
        r = np.random.random()
        if r < 0.10:  # 10% 電話番号
            notes.append(f"連絡先: 090-{np.random.randint(1000,9999)}-{np.random.randint(1000,9999)}")
        elif r < 0.18:  # 8% メールアドレス
            notes.append(f"問い合わせ: user{i}@personal-email.com")
        elif r < 0.23:  # 5% クレジットカード風
            notes.append(f"カード: {np.random.randint(1000,9999)}-{np.random.randint(1000,9999)}-{np.random.randint(1000,9999)}-{np.random.randint(1000,9999)}")
        elif r < 0.26:  # 3% マイナンバー風
            notes.append(f"番号: {np.random.randint(100000000000, 999999999999)}")
        else:
            notes.append(f"通常のメモ {i}")

    # 住所欄
    addresses = []
    for i in range(n):
        if np.random.random() < 0.15:  # 15% 詳細住所
            addresses.append(f"東京都渋谷区神南1-{np.random.randint(1,30)}-{np.random.randint(1,20)} サンプルマンション{np.random.randint(100,999)}号室")
        else:
            addresses.append(f"東京都")

    df = pd.DataFrame({
        "id": range(1, n + 1),
        "user_name": [f"User_{i}" for i in range(1, n + 1)],
        "notes": notes,
        "address": addresses,
        "status": np.random.choice(["active", "inactive"], n),
    })

    return df


def generate_case8_date_format_inconsistency(seed: int = 42) -> pd.DataFrame:
    """
    Case 8: Date Format Inconsistency - 日付フォーマット混在

    問題:
    - 複数の日付フォーマットが混在
    - パースできない日付文字列
    """
    np.random.seed(seed)
    n = 400

    # 様々な日付フォーマット
    date_formats = [
        "2024-01-15",           # ISO format
        "2024/01/15",           # Slash format
        "01-15-2024",           # US format
        "15/01/2024",           # EU format
        "Jan 15, 2024",         # Text format
        "2024年1月15日",        # Japanese format
        "20240115",             # Compact format
        "15-Jan-2024",          # Mixed format
        "invalid_date",         # Invalid
        "N/A",                  # N/A
        "",                     # Empty
    ]

    created_dates = np.random.choice(date_formats[:8], n).tolist()
    # 無効な日付を混入
    for i in np.random.choice(n, int(n * 0.08), replace=False):
        created_dates[i] = np.random.choice(date_formats[8:])

    updated_dates = []
    for i in range(n):
        fmt = np.random.choice(date_formats[:8])
        updated_dates.append(fmt)

    df = pd.DataFrame({
        "id": range(1, n + 1),
        "created_at": created_dates,
        "updated_at": updated_dates,
        "event_date": np.random.choice(date_formats[:7], n),
    })

    return df


# ============================================
# データセット生成ファクトリ
# ============================================

@pytest.fixture(scope="session")
def dataset_generator():
    """
    テストケース名を受け取り、データを返すファクトリ

    Returns:
        - case1-4: (df_ref, df_cur) のタプル
        - case5-8: df のみ
    """
    def _generator(case_name: str, seed: int = 42):
        generators = {
            "case1": lambda: generate_case1_label_chaos(seed),
            "case2": lambda: generate_case2_silent_drift(seed),
            "case3": lambda: generate_case3_cardinality_explosion(seed),
            "case4": lambda: generate_case4_type_null_corruption(seed),
            "case5": lambda: generate_case5_logic_error(seed),
            "case6": lambda: generate_case6_whitespace_issues(seed),
            "case7": lambda: generate_case7_pii_leakage(seed),
            "case8": lambda: generate_case8_date_format_inconsistency(seed),
        }
        if case_name not in generators:
            raise ValueError(f"Unknown case: {case_name}. Available: {list(generators.keys())}")
        return generators[case_name]()

    return _generator


# ============================================
# 期待結果定義
# ============================================

def get_expected_results() -> Dict[str, Dict[str, Any]]:
    """各ケースの期待される検出結果"""
    return {
        "case1": {
            "new_labels": {"category": ["Unknown", "Other", "Elec", "ELECTRONICS"]},
            "fuzzy_matches": {"Elec": "Electronics", "ELECTRONICS": "Electronics"},
            "expected_status": "WARNING",
        },
        "case2": {
            "psi_threshold": 0.25,
            "columns_with_drift": ["user_segment", "device_type"],
            "expected_status": "CRITICAL",
        },
        "case3": {
            "cardinality_threshold": 50,
            "exploded_columns": ["location", "product_code"],
            "expected_status": "WARNING",
        },
        "case4": {
            "type_errors": {"price": ["N/A", "TBD", "-", "null", ""]},
            "null_spike_threshold": 0.10,
            "null_spike_columns": ["quantity"],
            "expected_status": "ERROR",
        },
        "case5": {
            "invalid_age_count_min": 15,
            "date_logic_error_count_min": 10,
            "expected_status": "ERROR",
        },
        "case6": {
            "whitespace_affected_columns": ["name", "category", "email"],
            "trim_required": True,
            "expected_status": "WARNING",
        },
        "case7": {
            "pii_types": ["PHONE", "EMAIL", "CREDIT_CARD", "ID_NUMBER"],
            "pii_detected": True,
            "expected_status": "CRITICAL",
        },
        "case8": {
            "format_count_min": 3,
            "parse_error_rate_min": 0.05,
            "expected_status": "WARNING",
        },
    }


@pytest.fixture
def expected_results():
    """期待結果を返すフィクスチャ"""
    return get_expected_results()
