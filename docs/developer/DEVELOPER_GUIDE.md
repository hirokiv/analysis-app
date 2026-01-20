# 開発者ガイド

このドキュメントは、線形回帰デモアプリケーションの開発・拡張を行う開発者向けのガイドです。

## 目次

1. [開発環境のセットアップ](#1-開発環境のセットアップ)
2. [プロジェクト構成](#2-プロジェクト構成)
3. [Streamlit アプリの構造](#3-streamlit-アプリの構造)
4. [開発ワークフロー](#4-開発ワークフロー)
5. [コーディング規約](#5-コーディング規約)
6. [トラブルシューティング](#6-トラブルシューティング)

---

## 1. 開発環境のセットアップ

### 1.1 必要なツール

- Python 3.10+
- uv (パッケージマネージャー)
- Git

### 1.2 初期セットアップ

```bash
# リポジトリのクローン
git clone <repository-url>
cd logistic-regression-demo

# backend ディレクトリに移動
cd backend

# uv で仮想環境を作成
uv venv

# 仮想環境をアクティベート
source .venv/bin/activate  # macOS/Linux
# .venv\Scripts\activate   # Windows

# 依存関係のインストール
uv pip install -r requirements.txt
```

### 1.3 アプリの起動

```bash
# Streamlit アプリを起動
streamlit run streamlit_app.py --server.port 8501

# ブラウザで http://localhost:8501 にアクセス
```

### 1.4 開発モード

Streamlit は自動リロード機能があるため、ファイルを保存すると自動的にアプリが更新されます。

---

## 2. プロジェクト構成

```
logistic-regression-demo/
├── backend/
│   ├── streamlit_app.py      # メインアプリケーション
│   ├── requirements.txt      # Python依存関係
│   ├── .venv/                # 仮想環境（gitignore）
│   └── app/                  # FastAPI（オプション）
│       ├── main.py           # FastAPIエントリーポイント
│       ├── core/             # 設定・DB接続
│       ├── routers/          # APIルーター
│       ├── schemas/          # Pydanticスキーマ
│       └── services/         # ビジネスロジック
├── docs/
│   ├── DESIGN_SPEC.md        # 設計仕様書
│   ├── DEVELOPER_GUIDE.md    # 開発者ガイド（本ドキュメント）
│   ├── MODEL_EXTENSION_GUIDE.md  # モデル拡張ガイド
│   └── DATA_PROCESSING.md    # データ処理ガイド
├── supabase/
│   └── migrations/           # DBマイグレーション
├── README.md
└── .gitignore
```

---

## 3. Streamlit アプリの構造

### 3.1 ファイル構成（streamlit_app.py）

```python
# 1. インポート
import streamlit as st
import pandas as pd
# ...

# 2. ページ設定
st.set_page_config(...)

# 3. Session State 初期化
if "df" not in st.session_state:
    st.session_state.df = None
# ...

# 4. モデル定義（AVAILABLE_MODELS）
AVAILABLE_MODELS = {...}

# 5. タブ定義
tab1, tab2, tab3, tab4 = st.tabs([...])

# 6. 各タブの実装
with tab1:  # データタブ
    ...
with tab2:  # 可視化タブ
    ...
with tab3:  # モデル学習タブ
    ...
with tab4:  # 予測タブ
    ...
```

### 3.2 Session State

Streamlit はスクリプトが再実行されるため、状態は `st.session_state` で管理します。

| キー | 型 | 説明 |
|------|-----|------|
| `df` | DataFrame | 現在のデータ（Truncate後） |
| `df_original` | DataFrame | 元データ |
| `model` | sklearn model | 学習済みモデル |
| `model_type` | str | モデル種別 |
| `features_used` | list | 使用した特徴量 |
| `target_name` | str | 目的変数名 |
| `truncate_history` | list | Truncate履歴 |
| `train_result` | dict | 学習結果 |

### 3.3 データの流れ

```
1. データ読み込み
   └─> df_original, df に保存

2. Truncate（オプション）
   └─> df を更新（df_original は保持）

3. 可視化
   └─> df を使用

4. モデル学習
   └─> df を使用 → model, train_result に保存

5. 予測
   └─> model を使用
```

---

## 4. 開発ワークフロー

### 4.1 新機能の追加

1. **設計**: `docs/DESIGN_SPEC.md` を更新
2. **実装**: `streamlit_app.py` を編集
3. **テスト**: ブラウザで動作確認
4. **ドキュメント**: 関連ドキュメントを更新

### 4.2 デバッグ

```python
# デバッグ用の出力
st.write("Debug:", variable)

# Session State の確認
st.write(st.session_state)

# エラー詳細の表示
import traceback
try:
    # 処理
except Exception as e:
    st.error(f"Error: {e}")
    st.code(traceback.format_exc())
```

### 4.3 パフォーマンス最適化

```python
# キャッシュの活用
@st.cache_data
def load_data():
    return fetch_california_housing()

# 大量データの場合はサンプリング
df_sample = df.sample(min(1000, len(df)))
```

---

## 5. コーディング規約

### 5.1 Python スタイル

- PEP 8 に準拠
- 型ヒントを推奨
- docstring は必要な場合のみ

### 5.2 Streamlit 特有の規約

```python
# セクション区切りにはコメントを使用
# ========== データタブ ==========
with tab1:
    ...

# サブセクションには markdown の区切り線
st.markdown("---")

# 日本語でユーザー向けテキストを記述
st.header("モデル学習")
st.warning("⚠️ データを読み込んでください")
```

### 5.3 命名規約

| 対象 | 規約 | 例 |
|------|------|-----|
| 変数 | snake_case | `df_original`, `selected_features` |
| 関数 | snake_case | `load_data()`, `train_model()` |
| 定数 | UPPER_CASE | `AVAILABLE_MODELS` |
| Session State キー | snake_case | `st.session_state.model_type` |

---

## 6. トラブルシューティング

### 6.1 よくある問題

#### Session State がリセットされる

```python
# 問題: ボタンクリック後に状態がリセット
# 解決: st.rerun() を使用し、Session State で状態管理
st.session_state.df = new_df
st.rerun()
```

#### ウィジェットの key エラー

```python
# 問題: DuplicateWidgetID エラー
# 解決: 一意の key を指定
st.selectbox("選択", options, key="unique_key_1")
st.selectbox("選択", options, key="unique_key_2")
```

#### 大きなデータでパフォーマンス低下

```python
# 解決1: サンプリング
df_display = df.sample(min(100, len(df)))
st.dataframe(df_display)

# 解決2: キャッシュ
@st.cache_data
def expensive_computation(df):
    return df.describe()
```

### 6.2 ログの確認

```bash
# Streamlit のログを確認
streamlit run streamlit_app.py 2>&1 | tee app.log

# より詳細なログ
streamlit run streamlit_app.py --logger.level=debug
```

### 6.3 依存関係の問題

```bash
# 依存関係の再インストール
uv pip install -r requirements.txt --force-reinstall

# 特定パッケージのバージョン確認
uv pip show streamlit
```

---

## 関連ドキュメント

- [設計仕様書](../prototyping/DESIGN_SPEC.md)
- [モデル拡張ガイド](./MODEL_EXTENSION_GUIDE.md)
- [データ処理ガイド](./DATA_PROCESSING.md)

---

**更新日**: 2025-01-16
