# 回帰・分類デモ

機械学習による住宅価格予測のデモアプリケーション。

## 技術スタック

- **フロントエンド**: Streamlit
- **バックエンド**: FastAPI (オプション)
- **データベース**: Supabase
- **機械学習**: scikit-learn, LightGBM
- **可視化**: Plotly, Matplotlib
- **ドキュメント**: MkDocs (Material テーマ)

## セットアップ

```bash
cd backend

# 仮想環境の作成
uv venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 依存関係のインストール
uv pip install -r requirements.txt
uv pip install streamlit plotly
```

## 起動方法

### Streamlit (推奨)

```bash
cd backend
.venv/bin/streamlit run streamlit_app.py --server.port 8501
```

ブラウザで http://localhost:8501 にアクセス

### FastAPI

```bash
cd backend
make api
# または
uv run uvicorn app.main:app --reload --port 8000
```

| URL | 説明 |
|-----|------|
| http://localhost:8000/docs | Swagger UI |
| http://localhost:8000/redoc | ReDoc |

#### 主要エンドポイント

| エンドポイント | 説明 |
|---------------|------|
| `GET /api/datasets` | データセット一覧 |
| `POST /api/datasets` | データセットアップロード |
| `GET /api/models` | モデル一覧 |
| `POST /api/models` | モデルアップロード |

詳細: [API Reference](docs/api/index.md)

## 機能

| タブ | 機能 |
|------|------|
| 📁 データ | サンプルデータ読み込み、CSVアップロード |
| 📈 可視化 | 散布図、相関係数、ヒートマップ |
| 🤖 モデル学習 | 特徴量選択、学習実行、結果表示 |
| 🔮 予測 | 入力値から住宅価格を予測 |

## データセット

California Housing Dataset (scikit-learn)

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

## 開発者ドキュメント (MkDocs)

### 起動方法

```bash
# backendディレクトリで実行
cd backend
make docs
```

### アクセス

| URL | 説明 |
|-----|------|
| http://localhost:8080 | MkDocs 直接アクセス |
| http://localhost:8501/?devdocs | Streamlit 内に埋め込み表示 |

### ポート割り当て

| ポート | サービス |
|--------|----------|
| 8501 | Streamlit (`make run`) |
| 8080 | MkDocs (`make docs`) |

> `?devdocs` は開発者向けの隠しパラメータです

### ドキュメント内容

- **モデル仕様**: 線形回帰、ロジスティック回帰、LightGBM
- **開発者ガイド**: 設計仕様、モデル拡張ガイド、データ処理

## ディレクトリ構成

```
.
├── backend/
│   ├── streamlit_app.py      # Streamlit アプリ
│   ├── setup_db.py           # DBセットアップスクリプト
│   ├── app/
│   │   ├── main.py           # FastAPI エントリーポイント
│   │   ├── core/             # 設定・DB接続
│   │   ├── routers/          # APIエンドポイント
│   │   ├── schemas/          # Pydanticスキーマ
│   │   └── services/         # ビジネスロジック
│   └── requirements.txt
├── supabase/
│   └── migrations/           # DBマイグレーション
├── docs/
│   ├── index.md              # ドキュメントホーム
│   ├── models/               # モデル仕様書
│   └── *.md                  # 開発者ガイド
└── mkdocs.yml                # MkDocs設定
```

## Supabase ローカル環境 (オプション)

```bash
# Supabase CLI が必要
supabase start
```

### ローカル URL 一覧

| サービス | URL |
|----------|-----|
| Supabase Studio | http://localhost:54343 |
| Database (PostgreSQL) | postgresql://postgres:postgres@127.0.0.1:54342/postgres |
| API | http://localhost:54341 |
| Inbucket (メール確認) | http://localhost:54344 |

> **設定ファイル**: `supabase/config.toml` でポート番号を変更可能

## ライセンス

MIT
