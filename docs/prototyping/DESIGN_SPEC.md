# 線形回帰デモアプリケーション 設計仕様書

## 1. システム概要

California Housing データセットを使用した線形回帰モデルのデモアプリケーション。
データの可視化、外れ値処理（Truncate）、モデルの学習、予測結果の確認をWebブラウザ上で行える。

### 1.1 技術スタック

| レイヤー | 技術 |
|---------|------|
| フロントエンド | Streamlit |
| バックエンド | FastAPI (Python) - オプション |
| データベース | Supabase (PostgreSQL) - オプション |
| 機械学習 | scikit-learn |
| 可視化 | Plotly |

---

## 2. アーキテクチャ

### 2.1 Streamlit アプリ（推奨）

```
┌─────────────────────────────────────────────────────────┐
│              Streamlit Application                       │
│  ┌─────────┬─────────┬─────────┬─────────┐             │
│  │ データ  │ 可視化  │ モデル  │ 予測    │  ← タブUI   │
│  │         │         │ 学習    │         │             │
│  └─────────┴─────────┴─────────┴─────────┘             │
│                                                          │
│  ┌──────────────────────────────────────────────────┐  │
│  │              Session State                         │  │
│  │  - df (現在のDataFrame)                           │  │
│  │  - df_original (元データ)                         │  │
│  │  - model (学習済みモデル)                         │  │
│  │  - truncate_history (Truncate履歴)                │  │
│  └──────────────────────────────────────────────────┘  │
│                                                          │
│  ┌──────────────────────────────────────────────────┐  │
│  │              scikit-learn                          │  │
│  │  - LinearRegression                                │  │
│  │  - (将来: Ridge, Lasso, LightGBM, XGBoost)        │  │
│  └──────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

### 2.2 FastAPI + Supabase（オプション）

```
┌─────────────────────────────────────────────────────────┐
│                  Backend (FastAPI)                       │
│  ┌──────────────┬──────────────┬──────────────┐        │
│  │ /api/data    │ /api/model   │ /api/predict │        │
│  └──────────────┴──────────────┴──────────────┘        │
└─────────────────────┬───────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────┐
│                   Supabase (PostgreSQL)                  │
│  ┌──────────────┬──────────────┬──────────────┐        │
│  │ datasets     │ models       │ predictions  │        │
│  └──────────────┴──────────────┴──────────────┘        │
└─────────────────────────────────────────────────────────┘
```

---

## 3. Streamlit アプリ設計

### 3.1 タブ構成

| タブ名 | 機能 |
|--------|------|
| **📁 データ** | データセット読み込み、統計情報、Truncate（外れ値処理）|
| **📈 可視化** | 散布図、相関係数、ヒートマップ |
| **🤖 モデル学習** | モデル選択、特徴量選択、学習実行、数式表示 |
| **🔮 予測** | 入力値から住宅価格を予測 |

### 3.2 Session State 構造

```python
st.session_state = {
    "df": pd.DataFrame,           # 現在のデータ（Truncate後）
    "df_original": pd.DataFrame,  # 元データ
    "model": sklearn model,       # 学習済みモデル
    "model_type": str,            # モデル種別
    "features_used": list,        # 使用した特徴量
    "target_name": str,           # 目的変数名
    "truncate_history": list,     # Truncate履歴
    "train_result": dict,         # 学習結果
}
```

### 3.3 ファイル構成

```
backend/
├── streamlit_app.py      # メインアプリケーション
├── requirements.txt      # Python依存関係
└── app/                  # FastAPI（オプション）
    ├── main.py
    ├── core/
    ├── routers/
    ├── schemas/
    └── services/
```

---

## 4. 機能詳細

### 4.1 データタブ

- **データ読み込み**: California Housing (scikit-learn) または CSV アップロード
- **統計情報表示**: describe() による基本統計
- **Truncate機能**:
  - パーセンタイル指定（例: 1% - 99%）
  - Min/Max手動指定
  - 分布比較グラフ（Before/After）
  - Truncate履歴の保存・JSON エクスポート

### 4.2 可視化タブ

- **散布図**: 特徴量 vs 目的変数
- **相関係数**: 棒グラフで各特徴量との相関を表示
- **ヒートマップ**: 相関行列の可視化

### 4.3 モデル学習タブ

- **モデル選択**: 線形回帰（将来: Ridge, Lasso, LightGBM等）
- **特徴量選択**: マルチセレクト
- **テストサイズ**: スライダー（10% - 50%）
- **結果表示**:
  - R² Score, MSE, MAE
  - モデル数式（LaTeX）
  - コード形式（Python関数）
  - 係数一覧
  - 予測 vs 実測プロット

### 4.4 予測タブ

- 特徴量の入力フォーム
- 予測結果表示
- 住宅価格換算表示

---

## 5. データセット

### 5.1 California Housing Dataset

| 特徴量 | 説明 |
|--------|------|
| MedInc | 世帯収入の中央値 |
| HouseAge | 住宅の築年数 |
| AveRooms | 平均部屋数 |
| AveBedrms | 平均寝室数 |
| Population | 人口 |
| AveOccup | 平均世帯人数 |
| Latitude | 緯度 |
| Longitude | 経度 |
| **PRICE** | **住宅価格（目的変数）** |

---

## 6. モデル拡張設計

### 6.1 対応予定モデル

| モデル | 説明 | 数式表示 |
|--------|------|----------|
| 線形回帰 | 基本的な線形回帰 | ✅ |
| Ridge回帰 | L2正則化付き | ✅ |
| Lasso回帰 | L1正則化付き | ✅ |
| LightGBM | 勾配ブースティング | ❌ |
| XGBoost | 勾配ブースティング | ❌ |

### 6.2 モデル定義構造

```python
AVAILABLE_MODELS = {
    "model_key": {
        "name": "表示名",
        "description": "説明",
        "has_equation": True/False,  # 数式表示可能か
        "hyperparameters": {...}     # ハイパーパラメータ
    }
}
```

---

## 7. 環境変数

```env
# Backend (.env) - オプション
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_SERVICE_KEY=xxx
```

---

## 8. 起動方法

### Streamlit（推奨）

```bash
cd backend
source .venv/bin/activate
streamlit run streamlit_app.py --server.port 8501
```

### FastAPI（オプション）

```bash
cd backend
source .venv/bin/activate
uvicorn app.main:app --reload --port 8000
```

---

**作成日**: 2025-01-15
**更新日**: 2025-01-16
**バージョン**: 2.0
