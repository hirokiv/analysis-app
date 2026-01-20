# API・データアーキテクチャ設計書

## 1. 概要

### 1.1 目的
- モジュール間（Model Learning, Cleansing, Ratebook）でのデータ共有を実現
- Supabaseを中央データストアとして活用し、セッション間でのデータ永続化を可能にする
- FastAPI バックエンドを介した統一的なデータアクセスを提供

### 1.2 現状の課題
| 課題 | 詳細 |
|------|------|
| データ共有が手動 | モデルやデータセットの受け渡しがファイルダウンロード→アップロード |
| セッション永続化の制限 | 大きなデータ（DataFrame, モデル）の保存でタイムアウト発生 |
| モジュール間連携なし | 各モジュールが独立して動作、データの再利用が困難 |

### 1.3 解決方針
- Supabase（Database + Storage）を中央データストアとして利用
- 大きなバイナリデータはSupabase Storageに保存
- メタデータはSupabase Databaseに保存
- FastAPI経由でCRUD操作を提供

---

## 2. システムアーキテクチャ

### 2.1 全体構成

```
┌─────────────────────────────────────────────────────────┐
│                    Streamlit Apps                        │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │Model Learning│  │  Cleansing   │  │   Ratebook   │  │
│  │              │  │              │  │              │  │
│  │ - データ読込 │  │ - 品質分析   │  │ - モデル選択 │  │
│  │ - モデル学習 │  │ - クレンジング│  │ - 最適化実行 │  │
│  │ - 結果保存   │  │ - 結果保存   │  │ - 結果保存   │  │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  │
└─────────┼─────────────────┼─────────────────┼───────────┘
          │                 │                 │
          ▼                 ▼                 ▼
┌─────────────────────────────────────────────────────────┐
│                   FastAPI Backend                        │
│                                                          │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐     │
│  │ /api/       │  │ /api/       │  │ /api/       │     │
│  │ datasets    │  │ models      │  │ results     │     │
│  └─────────────┘  └─────────────┘  └─────────────┘     │
│                                                          │
│  ┌───────────────────────────────────────────────────┐  │
│  │              Repository Layer                      │  │
│  │  DatasetRepository | ModelRepository | ...        │  │
│  └───────────────────────────────────────────────────┘  │
└───────────────────────────┬─────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────┐
│                       Supabase                           │
│                                                          │
│  ┌─────────────────────┐  ┌─────────────────────────┐  │
│  │     PostgreSQL      │  │       Storage           │  │
│  │  ┌───────────────┐  │  │  ┌─────────────────┐   │  │
│  │  │   datasets    │  │  │  │ datasets/       │   │  │
│  │  │   models      │  │  │  │   {id}/data.parquet│ │  │
│  │  │   results     │  │  │  │ models/         │   │  │
│  │  │   app_settings│  │  │  │   {id}/model.joblib│ │  │
│  │  └───────────────┘  │  │  └─────────────────┘   │  │
│  └─────────────────────┘  └─────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

### 2.2 データフロー

```
[Cleansing Module]
    │
    ├─ 1. CSVアップロード
    │      └─> POST /api/datasets (raw data)
    │
    ├─ 2. クレンジング実行
    │      └─> ローカル処理
    │
    └─ 3. 結果保存
           └─> POST /api/datasets (cleaned data)
                    │
                    ▼
[Model Learning Module]
    │
    ├─ 4. データ選択
    │      └─> GET /api/datasets (list)
    │      └─> GET /api/datasets/{id} (load)
    │
    ├─ 5. モデル学習
    │      └─> ローカル処理
    │
    └─ 6. モデル保存
           └─> POST /api/models
                    │
                    ▼
[Ratebook Module]
    │
    ├─ 7. モデル選択
    │      └─> GET /api/models (list)
    │      └─> GET /api/models/{id} (load)
    │
    ├─ 8. 最適化実行
    │      └─> ローカル処理
    │
    └─ 9. 結果保存
           └─> POST /api/results
```

---

## 3. データベース設計

### 3.1 ER図

```
┌────────────────────────┐       ┌──────────────────────────┐
│    stored_datasets     │       │   stored_dataset_files   │
├────────────────────────┤       ├──────────────────────────┤
│ id (PK)                │◄──────│ dataset_id (FK)          │
│ name                   │       │ id (PK)                  │
│ description            │       │ storage_path             │
│ source_module          │       │ file_type                │
│ row_count              │       │ size_bytes               │
│ column_names           │       └──────────────────────────┘
│ created_at             │
│ created_by             │
└────────────┬───────────┘
             │
             │ 1:N
             ▼
┌────────────────────────┐       ┌──────────────────────────┐
│     stored_models      │       │   stored_model_files     │
├────────────────────────┤       ├──────────────────────────┤
│ id (PK)                │◄──────│ model_id (FK)            │
│ name                   │       │ id (PK)                  │
│ model_type             │       │ storage_path             │
│ task_type              │       │ format                   │
│ features               │       └──────────────────────────┘
│ metrics                │
│ dataset_id (FK)        │───────► stored_datasets.id
│ created_at             │
│ created_by             │
└────────────┬───────────┘
             │
             │ 1:N
             ▼
┌──────────────────────────────────┐
│  stored_optimization_results     │
├──────────────────────────────────┤
│ id (PK)                          │
│ model_id (FK)                    │
│ config                           │
│ results                          │
│ created_at                       │
└──────────────────────────────────┘
```

> **Note**: テーブル名は `stored_` プレフィックスを使用（既存テーブルとの競合回避）

### 3.2 テーブル定義

#### datasets
| カラム | 型 | 説明 |
|--------|-----|------|
| id | UUID | 主キー |
| name | TEXT | データセット名 |
| description | TEXT | 説明（任意） |
| source_module | TEXT | 作成元モジュール: `cleansing`, `model_learning`, `ratebook` |
| row_count | INTEGER | 行数 |
| column_names | JSONB | カラム名リスト |
| created_at | TIMESTAMPTZ | 作成日時 |
| created_by | TEXT | 作成者（session_id） |

#### dataset_files
| カラム | 型 | 説明 |
|--------|-----|------|
| id | UUID | 主キー |
| dataset_id | UUID | datasets.id への外部キー |
| storage_path | TEXT | Supabase Storage内のパス |
| file_type | TEXT | ファイル形式: `parquet`, `csv` |
| size_bytes | BIGINT | ファイルサイズ |

#### models
| カラム | 型 | 説明 |
|--------|-----|------|
| id | UUID | 主キー |
| name | TEXT | モデル名 |
| model_type | TEXT | `linear_regression`, `logistic_regression`, `lightgbm_regressor`, `lightgbm_classifier` |
| task_type | TEXT | `regression`, `classification` |
| features | JSONB | 使用した特徴量リスト |
| metrics | JSONB | 評価指標（R2, MSE, Accuracy等） |
| dataset_id | UUID | 学習に使用したデータセットID |
| created_at | TIMESTAMPTZ | 作成日時 |
| created_by | TEXT | 作成者 |

#### model_files
| カラム | 型 | 説明 |
|--------|-----|------|
| id | UUID | 主キー |
| model_id | UUID | models.id への外部キー |
| storage_path | TEXT | Supabase Storage内のパス |
| format | TEXT | シリアライズ形式: `joblib`, `pickle` |

#### optimization_results
| カラム | 型 | 説明 |
|--------|-----|------|
| id | UUID | 主キー |
| model_id | UUID | models.id への外部キー |
| config | JSONB | 最適化設定（制約条件等） |
| results | JSONB | 最適化結果 |
| created_at | TIMESTAMPTZ | 作成日時 |

### 3.3 マイグレーションSQL

```sql
-- 20240120_create_data_tables.sql

-- データセット管理
CREATE TABLE datasets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    description TEXT,
    source_module TEXT NOT NULL CHECK (source_module IN ('cleansing', 'model_learning', 'ratebook', 'upload')),
    row_count INTEGER,
    column_names JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    created_by TEXT
);

CREATE INDEX idx_datasets_source_module ON datasets(source_module);
CREATE INDEX idx_datasets_created_at ON datasets(created_at DESC);

-- データセットファイル
CREATE TABLE dataset_files (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id UUID NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
    storage_path TEXT NOT NULL,
    file_type TEXT DEFAULT 'parquet' CHECK (file_type IN ('parquet', 'csv')),
    size_bytes BIGINT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_dataset_files_dataset_id ON dataset_files(dataset_id);

-- モデル管理
CREATE TABLE models (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    model_type TEXT NOT NULL,
    task_type TEXT NOT NULL CHECK (task_type IN ('regression', 'classification')),
    features JSONB,
    metrics JSONB,
    dataset_id UUID REFERENCES datasets(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    created_by TEXT
);

CREATE INDEX idx_models_model_type ON models(model_type);
CREATE INDEX idx_models_created_at ON models(created_at DESC);

-- モデルファイル
CREATE TABLE model_files (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    model_id UUID NOT NULL REFERENCES models(id) ON DELETE CASCADE,
    storage_path TEXT NOT NULL,
    format TEXT DEFAULT 'joblib' CHECK (format IN ('joblib', 'pickle')),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_model_files_model_id ON model_files(model_id);

-- 最適化結果
CREATE TABLE optimization_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    model_id UUID REFERENCES models(id) ON DELETE SET NULL,
    config JSONB,
    results JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    created_by TEXT
);

CREATE INDEX idx_optimization_results_model_id ON optimization_results(model_id);
CREATE INDEX idx_optimization_results_created_at ON optimization_results(created_at DESC);

-- RLS (Row Level Security) ポリシー
ALTER TABLE datasets ENABLE ROW LEVEL SECURITY;
ALTER TABLE dataset_files ENABLE ROW LEVEL SECURITY;
ALTER TABLE models ENABLE ROW LEVEL SECURITY;
ALTER TABLE model_files ENABLE ROW LEVEL SECURITY;
ALTER TABLE optimization_results ENABLE ROW LEVEL SECURITY;

-- サービスキー用ポリシー（全アクセス許可）
CREATE POLICY "Service key full access" ON datasets FOR ALL USING (true);
CREATE POLICY "Service key full access" ON dataset_files FOR ALL USING (true);
CREATE POLICY "Service key full access" ON models FOR ALL USING (true);
CREATE POLICY "Service key full access" ON model_files FOR ALL USING (true);
CREATE POLICY "Service key full access" ON optimization_results FOR ALL USING (true);
```

### 3.4 Storage バケット設定

```sql
-- Storage バケット作成（Supabase Dashboard または SQL）
INSERT INTO storage.buckets (id, name, public)
VALUES
    ('datasets', 'datasets', false),
    ('models', 'models', false);

-- バケットポリシー
CREATE POLICY "Service key access" ON storage.objects
FOR ALL USING (bucket_id IN ('datasets', 'models'));
```

---

## 4. API設計

### 4.1 エンドポイント一覧

| メソッド | パス | 説明 |
|----------|------|------|
| GET | /api/datasets | データセット一覧取得 |
| POST | /api/datasets | データセット作成 |
| GET | /api/datasets/{id} | データセット取得 |
| DELETE | /api/datasets/{id} | データセット削除 |
| GET | /api/models | モデル一覧取得 |
| POST | /api/models | モデル作成 |
| GET | /api/models/{id} | モデル取得 |
| DELETE | /api/models/{id} | モデル削除 |
| GET | /api/results | 最適化結果一覧取得 |
| POST | /api/results | 最適化結果作成 |
| GET | /api/results/{id} | 最適化結果取得 |

### 4.2 リクエスト/レスポンス仕様

#### POST /api/datasets

**Request:**
```
Content-Type: multipart/form-data

file: <binary>  # CSV or Parquet file
name: string
description: string (optional)
source_module: "cleansing" | "model_learning" | "ratebook" | "upload"
```

**Response:**
```json
{
    "id": "uuid",
    "name": "dataset_name",
    "description": "description",
    "source_module": "cleansing",
    "row_count": 1000,
    "column_names": ["col1", "col2", "col3"],
    "created_at": "2024-01-20T12:00:00Z"
}
```

#### GET /api/datasets

**Query Parameters:**
- `source_module` (optional): フィルタ条件
- `limit` (optional): 取得件数（デフォルト: 50）
- `offset` (optional): オフセット

**Response:**
```json
{
    "items": [
        {
            "id": "uuid",
            "name": "dataset_name",
            "source_module": "cleansing",
            "row_count": 1000,
            "column_names": ["col1", "col2"],
            "created_at": "2024-01-20T12:00:00Z"
        }
    ],
    "total": 100,
    "limit": 50,
    "offset": 0
}
```

#### GET /api/datasets/{id}

**Response:**
```
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="data.parquet"

<binary data>
```

または JSON メタデータのみ（`?metadata_only=true`）:
```json
{
    "id": "uuid",
    "name": "dataset_name",
    "row_count": 1000,
    "column_names": ["col1", "col2"],
    "file_type": "parquet",
    "size_bytes": 12345
}
```

#### POST /api/models

**Request:**
```
Content-Type: multipart/form-data

file: <binary>  # Joblib serialized model
name: string
model_type: "linear_regression" | "logistic_regression" | "lightgbm_regressor" | "lightgbm_classifier"
task_type: "regression" | "classification"
features: JSON string  # ["feature1", "feature2"]
metrics: JSON string   # {"r2": 0.95, "mse": 0.01}
dataset_id: uuid (optional)
```

**Response:**
```json
{
    "id": "uuid",
    "name": "model_name",
    "model_type": "linear_regression",
    "task_type": "regression",
    "features": ["feature1", "feature2"],
    "metrics": {"r2": 0.95, "mse": 0.01},
    "dataset_id": "uuid",
    "created_at": "2024-01-20T12:00:00Z"
}
```

---

## 5. Repository層実装

### 5.1 ディレクトリ構成

```
backend/lib/
├── __init__.py
├── database.py           # 既存: Supabaseクライアント
├── constants.py          # 既存: 定数
├── preprocessing.py      # 既存: 前処理
└── repositories/         # 新規
    ├── __init__.py
    ├── base.py           # 基底クラス
    ├── dataset_repository.py
    ├── model_repository.py
    └── result_repository.py
```

### 5.2 基底クラス

```python
# backend/lib/repositories/base.py
from abc import ABC, abstractmethod
from typing import TypeVar, Generic, Optional
from ..database import get_supabase_client

T = TypeVar('T')

class BaseRepository(ABC, Generic[T]):
    """リポジトリ基底クラス"""

    def __init__(self):
        self.client = get_supabase_client()
        if self.client is None:
            raise RuntimeError("Supabase client not available")

    @property
    @abstractmethod
    def table_name(self) -> str:
        pass

    @property
    @abstractmethod
    def bucket_name(self) -> str:
        pass

    @abstractmethod
    def save(self, data: T, **kwargs) -> str:
        """データを保存してIDを返す"""
        pass

    @abstractmethod
    def load(self, id: str) -> T:
        """IDからデータを読み込む"""
        pass

    @abstractmethod
    def list_all(self, **filters) -> list:
        """一覧を取得"""
        pass

    def delete(self, id: str) -> bool:
        """削除"""
        try:
            self.client.table(self.table_name).delete().eq("id", id).execute()
            return True
        except Exception:
            return False
```

### 5.3 DatasetRepository

```python
# backend/lib/repositories/dataset_repository.py
from dataclasses import dataclass
from typing import Optional
from datetime import datetime
import pandas as pd
import io

from .base import BaseRepository

@dataclass
class DatasetMetadata:
    id: str
    name: str
    description: Optional[str]
    source_module: str
    row_count: int
    column_names: list[str]
    created_at: datetime
    created_by: Optional[str] = None

class DatasetRepository(BaseRepository[pd.DataFrame]):
    """データセットリポジトリ"""

    @property
    def table_name(self) -> str:
        return "datasets"

    @property
    def bucket_name(self) -> str:
        return "datasets"

    def save(self, df: pd.DataFrame, name: str,
             source_module: str, description: str = None,
             created_by: str = None) -> str:
        """DataFrameを保存"""
        # 1. メタデータ保存
        metadata = {
            "name": name,
            "description": description,
            "source_module": source_module,
            "row_count": len(df),
            "column_names": df.columns.tolist(),
            "created_by": created_by,
        }
        result = self.client.table(self.table_name).insert(metadata).execute()
        dataset_id = result.data[0]["id"]

        # 2. Parquet形式でStorageに保存
        buffer = io.BytesIO()
        df.to_parquet(buffer, index=False, compression='snappy')
        buffer.seek(0)
        file_bytes = buffer.getvalue()

        storage_path = f"{dataset_id}/data.parquet"
        self.client.storage.from_(self.bucket_name).upload(
            storage_path, file_bytes,
            file_options={"content-type": "application/octet-stream"}
        )

        # 3. ファイル参照を保存
        self.client.table("dataset_files").insert({
            "dataset_id": dataset_id,
            "storage_path": storage_path,
            "file_type": "parquet",
            "size_bytes": len(file_bytes)
        }).execute()

        return dataset_id

    def load(self, dataset_id: str) -> pd.DataFrame:
        """DataFrameを読み込み"""
        # 1. ファイルパス取得
        result = self.client.table("dataset_files")\
            .select("storage_path")\
            .eq("dataset_id", dataset_id)\
            .single().execute()

        if not result.data:
            raise ValueError(f"Dataset not found: {dataset_id}")

        # 2. Storageから読み込み
        data = self.client.storage.from_(self.bucket_name)\
            .download(result.data["storage_path"])

        return pd.read_parquet(io.BytesIO(data))

    def get_metadata(self, dataset_id: str) -> DatasetMetadata:
        """メタデータのみ取得"""
        result = self.client.table(self.table_name)\
            .select("*")\
            .eq("id", dataset_id)\
            .single().execute()

        if not result.data:
            raise ValueError(f"Dataset not found: {dataset_id}")

        return DatasetMetadata(**result.data)

    def list_all(self, source_module: str = None,
                 limit: int = 50, offset: int = 0) -> list[DatasetMetadata]:
        """一覧取得"""
        query = self.client.table(self.table_name).select("*")

        if source_module:
            query = query.eq("source_module", source_module)

        result = query.order("created_at", desc=True)\
            .range(offset, offset + limit - 1).execute()

        return [DatasetMetadata(**row) for row in result.data]

    def delete(self, dataset_id: str) -> bool:
        """削除（Storageファイルも削除）"""
        try:
            # Storage削除
            storage_path = f"{dataset_id}/"
            self.client.storage.from_(self.bucket_name)\
                .remove([f"{dataset_id}/data.parquet"])

            # DB削除（CASCADE で dataset_files も削除）
            self.client.table(self.table_name)\
                .delete().eq("id", dataset_id).execute()

            return True
        except Exception:
            return False
```

### 5.4 ModelRepository

```python
# backend/lib/repositories/model_repository.py
from dataclasses import dataclass
from typing import Optional, Any
from datetime import datetime
import io
import joblib

from .base import BaseRepository

@dataclass
class ModelMetadata:
    id: str
    name: str
    model_type: str
    task_type: str
    features: list[str]
    metrics: dict
    dataset_id: Optional[str]
    created_at: datetime
    created_by: Optional[str] = None

class ModelRepository(BaseRepository[Any]):
    """モデルリポジトリ"""

    @property
    def table_name(self) -> str:
        return "models"

    @property
    def bucket_name(self) -> str:
        return "models"

    def save(self, model: Any, name: str, model_type: str,
             task_type: str, features: list[str], metrics: dict,
             dataset_id: str = None, created_by: str = None) -> str:
        """モデルを保存"""
        # 1. メタデータ保存
        metadata = {
            "name": name,
            "model_type": model_type,
            "task_type": task_type,
            "features": features,
            "metrics": metrics,
            "dataset_id": dataset_id,
            "created_by": created_by,
        }
        result = self.client.table(self.table_name).insert(metadata).execute()
        model_id = result.data[0]["id"]

        # 2. Joblibでシリアライズ
        buffer = io.BytesIO()
        joblib.dump(model, buffer)
        buffer.seek(0)
        file_bytes = buffer.getvalue()

        storage_path = f"{model_id}/model.joblib"
        self.client.storage.from_(self.bucket_name).upload(
            storage_path, file_bytes,
            file_options={"content-type": "application/octet-stream"}
        )

        # 3. ファイル参照を保存
        self.client.table("model_files").insert({
            "model_id": model_id,
            "storage_path": storage_path,
            "format": "joblib"
        }).execute()

        return model_id

    def load(self, model_id: str) -> Any:
        """モデルを読み込み"""
        result = self.client.table("model_files")\
            .select("storage_path")\
            .eq("model_id", model_id)\
            .single().execute()

        if not result.data:
            raise ValueError(f"Model not found: {model_id}")

        data = self.client.storage.from_(self.bucket_name)\
            .download(result.data["storage_path"])

        return joblib.load(io.BytesIO(data))

    def get_metadata(self, model_id: str) -> ModelMetadata:
        """メタデータのみ取得"""
        result = self.client.table(self.table_name)\
            .select("*")\
            .eq("id", model_id)\
            .single().execute()

        if not result.data:
            raise ValueError(f"Model not found: {model_id}")

        return ModelMetadata(**result.data)

    def list_all(self, model_type: str = None, task_type: str = None,
                 limit: int = 50, offset: int = 0) -> list[ModelMetadata]:
        """一覧取得"""
        query = self.client.table(self.table_name).select("*")

        if model_type:
            query = query.eq("model_type", model_type)
        if task_type:
            query = query.eq("task_type", task_type)

        result = query.order("created_at", desc=True)\
            .range(offset, offset + limit - 1).execute()

        return [ModelMetadata(**row) for row in result.data]
```

---

## 6. 実装計画

### Phase 1: 基盤整備（優先度: 高）
1. Supabaseマイグレーション作成・適用
2. Storage バケット作成
3. Repository層実装（Dataset, Model）
4. 単体テスト作成

### Phase 2: API実装（優先度: 中）
1. FastAPIエンドポイント実装
2. エラーハンドリング
3. API テスト作成

### Phase 3: UI統合（優先度: 中）
1. Model Learning: データ保存/読み込みUI
2. Cleansing: クレンジング結果保存UI
3. Ratebook: モデル選択UI

### Phase 4: 拡張（優先度: 低）
1. 最適化結果の保存
2. バージョン管理
3. 共有・エクスポート機能

---

## 7. 考慮事項

### 7.1 パフォーマンス
- 大きなファイルはParquet形式（圧縮）で保存
- メタデータとファイル実体を分離し、一覧取得を高速化
- 必要に応じてページネーション

### 7.2 セキュリティ
- Supabase Service Key はサーバーサイドのみで使用
- RLS（Row Level Security）でアクセス制御
- Storage バケットは非公開設定

### 7.3 エラーハンドリング
- Supabase接続エラー時のフォールバック（ローカルモード）
- アップロード失敗時のロールバック
- タイムアウト対策（大きなファイルの分割アップロード）

### 7.4 後方互換性
- 既存のセッションベース動作は維持
- 段階的にSupabase連携を追加
- 環境変数未設定時はローカルモードで動作

---

## 8. 付録

### 8.1 環境変数

```env
# .env
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_KEY=your-service-key

# Optional: API settings
API_HOST=0.0.0.0
API_PORT=8000
```

### 8.2 依存パッケージ

```toml
# pyproject.toml に追加
[project.dependencies]
supabase = ">=2.0.0"
fastapi = ">=0.100.0"
python-multipart = ">=0.0.6"  # ファイルアップロード用
pyarrow = ">=14.0.0"  # Parquet対応
```
