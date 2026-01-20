# データ処理ガイド

このドキュメントでは、アプリケーションのデータ処理機能について説明します。

## 目次

1. [データの読み込み](#1-データの読み込み)
2. [Truncate（外れ値処理）](#2-truncate外れ値処理)
3. [データの状態管理](#3-データの状態管理)
4. [Truncate履歴とエクスポート](#4-truncate履歴とエクスポート)
5. [カスタムデータの追加](#5-カスタムデータの追加)

---

## 1. データの読み込み

### 1.1 サンプルデータ（California Housing）

```python
from sklearn.datasets import fetch_california_housing

housing = fetch_california_housing()
df = pd.DataFrame(housing.data, columns=housing.feature_names)
df["PRICE"] = housing.target
```

#### データセットの特徴量

| 特徴量 | 説明 | 範囲 |
|--------|------|------|
| MedInc | 世帯収入の中央値（万ドル） | 0.5 - 15.0 |
| HouseAge | 住宅の築年数 | 1 - 52 |
| AveRooms | 平均部屋数 | 0.8 - 141.9 |
| AveBedrms | 平均寝室数 | 0.3 - 34.1 |
| Population | ブロック内人口 | 3 - 35,682 |
| AveOccup | 平均世帯人数 | 0.7 - 1,243.3 |
| Latitude | 緯度 | 32.5 - 42.0 |
| Longitude | 経度 | -124.3 - -114.3 |
| **PRICE** | **住宅価格（10万ドル単位）** | 0.15 - 5.0 |

### 1.2 CSVファイルのアップロード

```python
uploaded_file = st.file_uploader("CSVファイルをアップロード", type=["csv"])
if uploaded_file:
    df = pd.read_csv(uploaded_file)
```

#### CSVファイルの要件

- UTF-8 エンコーディング推奨
- 1行目にカラム名
- 数値データのみ（カテゴリカル変数は非対応）
- 目的変数は最後のカラム、または `PRICE` という名前

---

## 2. Truncate（外れ値処理）

### 2.1 Truncateの目的

外れ値はモデルの学習に悪影響を与える可能性があります：

- 線形回帰の場合、外れ値が回帰直線を大きく歪める
- 予測精度の低下
- モデルの汎化性能の低下

### 2.2 パーセンタイル指定

指定したパーセンタイル範囲外のデータを除外します。

```python
# 例: 1% - 99% の範囲でTruncate
lower_val = df[col].quantile(0.01)  # 1パーセンタイル
upper_val = df[col].quantile(0.99)  # 99パーセンタイル

df_truncated = df[
    (df[col] >= lower_val) & (df[col] <= upper_val)
]
```

#### パラメータ

| パラメータ | 説明 | 推奨値 |
|-----------|------|--------|
| 下限パーセンタイル | 除外する下位データの割合 | 1% - 5% |
| 上限パーセンタイル | 除外する上位データの割合 | 95% - 99% |

#### ユースケース

- **1% - 99%**: 極端な外れ値のみ除外（推奨）
- **5% - 95%**: より積極的な外れ値除外
- **10% - 90%**: 分布の中心部のみ使用

### 2.3 Min/Max手動指定

ドメイン知識に基づいて具体的な値を指定します。

```python
# 例: 住宅価格を0.5 - 4.5の範囲に制限
new_min = 0.5
new_max = 4.5

df_truncated = df[
    (df["PRICE"] >= new_min) & (df["PRICE"] <= new_max)
]
```

#### ユースケース

- 特定の価格帯のみを分析したい場合
- ドメイン知識で異常値の閾値が明確な場合
- 特定の地域（緯度・経度）のみを分析したい場合

### 2.4 複数変数のTruncate

複数の変数を同時にTruncateする場合、各変数の条件を AND で結合します：

```python
# MedInc と PRICE の両方をTruncate
df_truncated = df[
    (df["MedInc"] >= medinc_lower) & (df["MedInc"] <= medinc_upper) &
    (df["PRICE"] >= price_lower) & (df["PRICE"] <= price_upper)
]
```

**注意**: 複数変数をTruncateすると、除外される行数が増加します。

---

## 3. データの状態管理

### 3.1 Session State の構造

```python
st.session_state.df           # 現在のデータ（Truncate後）
st.session_state.df_original  # 元データ（変更なし）
```

### 3.2 データの流れ

```
読み込み時:
  df_original = データ
  df = データ（コピー）

Truncate時:
  df = Truncate処理(df_original)
  ※ df_original は変更しない

リセット時:
  df = df_original（コピー）
```

### 3.3 可視化・学習で使用されるデータ

**重要**: 可視化タブとモデル学習タブでは、常に `st.session_state.df`（Truncate後のデータ）が使用されます。

```python
# 可視化タブ
df = st.session_state.df  # Truncate後のデータ

# モデル学習タブ
df = st.session_state.df  # Truncate後のデータ
X = df[selected_features].values
y = df[target].values
```

---

## 4. Truncate履歴とエクスポート

### 4.1 履歴の構造

```python
truncate_info = {
    "timestamp": "2025-01-16T12:34:56",
    "method": "percentile",  # または "min_max"
    "lower_percentile": 1.0,  # percentile の場合のみ
    "upper_percentile": 99.0,  # percentile の場合のみ
    "columns": {
        "MedInc": {
            "lower_value": 0.4999,
            "upper_value": 15.0001,
            "original_min": 0.4999,
            "original_max": 15.0001
        },
        "PRICE": {
            "lower_value": 0.225,
            "upper_value": 4.789,
            "original_min": 0.14999,
            "original_max": 5.00001
        }
    },
    "rows_before": 20640,
    "rows_after": 20234,
    "rows_removed": 406
}
```

### 4.2 JSONエクスポート

履歴はJSON形式でダウンロード可能です：

```json
{
  "timestamp": "2025-01-16T12:34:56",
  "method": "percentile",
  "lower_percentile": 1.0,
  "upper_percentile": 99.0,
  "columns": {
    "MedInc": {
      "lower_value": 0.4999,
      "upper_value": 15.0001
    }
  },
  "rows_before": 20640,
  "rows_after": 20234,
  "rows_removed": 406
}
```

### 4.3 履歴の活用

エクスポートしたJSON設定を使って、同じTruncate処理を再現できます：

```python
import json

# 設定を読み込み
with open("truncate_config.json") as f:
    config = json.load(f)

# 設定を適用
df_truncated = df.copy()
for col, settings in config["columns"].items():
    df_truncated = df_truncated[
        (df_truncated[col] >= settings["lower_value"]) &
        (df_truncated[col] <= settings["upper_value"])
    ]
```

---

## 5. カスタムデータの追加

### 5.1 新しいサンプルデータセットの追加

```python
# streamlit_app.py に追加
if st.button("別のデータセットを読み込む"):
    from sklearn.datasets import load_diabetes

    diabetes = load_diabetes()
    df = pd.DataFrame(diabetes.data, columns=diabetes.feature_names)
    df["target"] = diabetes.target

    st.session_state.df = df.copy()
    st.session_state.df_original = df.copy()
    st.session_state.target_name = "target"
```

### 5.2 データ前処理の追加

必要に応じて前処理を追加できます：

```python
# 欠損値の処理
df = df.dropna()

# または補完
df = df.fillna(df.mean())

# 標準化（オプション）
from sklearn.preprocessing import StandardScaler
scaler = StandardScaler()
df[features] = scaler.fit_transform(df[features])
```

### 5.3 カテゴリカル変数の処理

現在のアプリケーションはカテゴリカル変数に対応していませんが、追加する場合：

```python
# One-Hot エンコーディング
df = pd.get_dummies(df, columns=["categorical_column"])

# Label エンコーディング
from sklearn.preprocessing import LabelEncoder
le = LabelEncoder()
df["categorical_column"] = le.fit_transform(df["categorical_column"])
```

---

## ベストプラクティス

### Truncate のベストプラクティス

1. **まず可視化で確認**: Truncate前に分布を確認し、外れ値の存在を把握
2. **保守的に開始**: まず 1% - 99% から始めて、必要に応じて調整
3. **履歴を保存**: 再現性のためにJSON設定をエクスポート
4. **元データを保持**: `df_original` は変更しないため、いつでもリセット可能

### データ品質のチェック

```python
# 欠損値の確認
df.isnull().sum()

# 基本統計の確認
df.describe()

# 外れ値の確認（IQR法）
Q1 = df.quantile(0.25)
Q3 = df.quantile(0.75)
IQR = Q3 - Q1
outliers = ((df < (Q1 - 1.5 * IQR)) | (df > (Q3 + 1.5 * IQR))).sum()
```

---

## 関連ドキュメント

- [設計仕様書](../prototyping/DESIGN_SPEC.md)
- [開発者ガイド](./DEVELOPER_GUIDE.md)
- [モデル拡張ガイド](./MODEL_EXTENSION_GUIDE.md)

---

**更新日**: 2025-01-16
