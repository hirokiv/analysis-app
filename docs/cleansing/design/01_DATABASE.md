# データベース層 詳細設計書

## 概要

クレンジングアプリのSupabase永続化層の詳細設計。

---

## テーブル関連図

```
cleansing_projects (1)
    │
    ├──< cleansing_datasets (N)
    │        │
    │        └──< cleansing_drift_reports (N)
    │
    ├──< cleansing_recipes (N)
    │        │
    │        └──< cleansing_recipe_history (N)
    │
    └──< cleansing_mappings (N)
```

---

## 詳細テーブル定義

### 1. cleansing_projects

| カラム | 型 | NULL | デフォルト | 説明 |
|--------|-----|------|----------|------|
| id | UUID | NO | uuid_generate_v4() | 主キー |
| name | VARCHAR(255) | NO | - | プロジェクト名 |
| description | TEXT | YES | NULL | 説明 |
| created_by | VARCHAR(100) | YES | NULL | 作成者（将来の認証用） |
| created_at | TIMESTAMP | NO | NOW() | 作成日時 |
| updated_at | TIMESTAMP | NO | NOW() | 更新日時 |
| status | VARCHAR(50) | NO | 'active' | ステータス: active/archived |
| settings | JSONB | NO | '{}' | プロジェクト設定 |

**settings JSONB 構造:**
```json
{
  "default_encoding": "utf-8",
  "date_format": "%Y-%m-%d",
  "drift_thresholds": {
    "psi_warning": 0.1,
    "psi_critical": 0.25
  }
}
```

---

### 2. cleansing_datasets

| カラム | 型 | NULL | デフォルト | 説明 |
|--------|-----|------|----------|------|
| id | UUID | NO | uuid_generate_v4() | 主キー |
| project_id | UUID | NO | - | FK: projects |
| name | VARCHAR(255) | NO | - | データセット名 |
| file_name | VARCHAR(255) | YES | NULL | 元ファイル名 |
| file_size | BIGINT | YES | NULL | ファイルサイズ(bytes) |
| row_count | INTEGER | YES | NULL | 行数 |
| column_count | INTEGER | YES | NULL | 列数 |
| columns_info | JSONB | YES | NULL | 列情報 |
| upload_at | TIMESTAMP | NO | NOW() | アップロード日時 |
| dataset_type | VARCHAR(50) | NO | 'current' | タイプ: current/reference |
| profiling_result | JSONB | YES | NULL | プロファイル結果キャッシュ |
| statistics | JSONB | YES | NULL | 基本統計量 |

**columns_info JSONB 構造:**
```json
[
  {
    "name": "pref",
    "dtype": "object",
    "null_count": 0,
    "null_percent": 0.0,
    "unique_count": 4,
    "sample_values": ["Tokyo", "Osaka", "Aichi"]
  }
]
```

**statistics JSONB 構造:**
```json
{
  "numeric": {
    "user_id": {"mean": 500.5, "std": 288.8, "min": 1, "max": 1000}
  },
  "categorical": {
    "pref": {"Tokyo": 400, "Osaka": 300, "Aichi": 200, "Fukuoka": 100}
  }
}
```

---

### 3. cleansing_recipes

| カラム | 型 | NULL | デフォルト | 説明 |
|--------|-----|------|----------|------|
| id | UUID | NO | uuid_generate_v4() | 主キー |
| project_id | UUID | NO | - | FK: projects |
| name | VARCHAR(255) | NO | - | レシピ名 |
| description | TEXT | YES | NULL | 説明 |
| version | INTEGER | NO | 1 | バージョン番号 |
| is_active | BOOLEAN | NO | true | アクティブフラグ |
| steps | JSONB | NO | '[]' | 変換ステップ |
| created_at | TIMESTAMP | NO | NOW() | 作成日時 |
| updated_at | TIMESTAMP | NO | NOW() | 更新日時 |
| created_by | VARCHAR(100) | YES | NULL | 作成者 |
| last_applied_at | TIMESTAMP | YES | NULL | 最終適用日時 |
| apply_count | INTEGER | NO | 0 | 適用回数 |

**steps JSONB 構造:** → 02_TRANSFORMS.md 参照

---

### 4. cleansing_recipe_history

| カラム | 型 | NULL | デフォルト | 説明 |
|--------|-----|------|----------|------|
| id | UUID | NO | uuid_generate_v4() | 主キー |
| recipe_id | UUID | NO | - | FK: recipes |
| dataset_id | UUID | YES | - | FK: datasets (SET NULL) |
| executed_at | TIMESTAMP | NO | NOW() | 実行日時 |
| execution_time_ms | INTEGER | YES | NULL | 実行時間(ms) |
| status | VARCHAR(50) | YES | NULL | success/failed/partial |
| rows_processed | INTEGER | YES | NULL | 処理行数 |
| rows_affected | INTEGER | YES | NULL | 影響行数 |
| errors | JSONB | YES | NULL | エラー情報 |
| output_file_path | TEXT | YES | NULL | 出力ファイルパス |
| output_statistics | JSONB | YES | NULL | 出力統計 |

---

### 5. cleansing_drift_reports

| カラム | 型 | NULL | デフォルト | 説明 |
|--------|-----|------|----------|------|
| id | UUID | NO | uuid_generate_v4() | 主キー |
| project_id | UUID | NO | - | FK: projects |
| current_dataset_id | UUID | YES | - | FK: datasets |
| reference_dataset_id | UUID | YES | - | FK: datasets |
| created_at | TIMESTAMP | NO | NOW() | 作成日時 |
| overall_drift_score | FLOAT | YES | NULL | 総合ドリフトスコア |
| column_reports | JSONB | YES | NULL | 列ごと詳細 |
| new_labels | JSONB | YES | NULL | 新規ラベル |
| missing_labels | JSONB | YES | NULL | 消失ラベル |
| distribution_changes | JSONB | YES | NULL | 分布変化 |
| alert_level | VARCHAR(20) | YES | NULL | info/warning/critical |
| alerts | JSONB | YES | NULL | アラート一覧 |

**column_reports JSONB 構造:**
```json
{
  "pref": {
    "drift_detected": true,
    "psi_score": 0.35,
    "new_labels": ["Tokyo-to", "Hokkaido"],
    "missing_labels": ["Tokyo"],
    "distribution_change": {
      "Tokyo": {"ref": 0.40, "cur": 0.0, "diff": -0.40},
      "Tokyo-to": {"ref": 0.0, "cur": 0.35, "diff": 0.35}
    }
  }
}
```

---

### 6. cleansing_mappings

| カラム | 型 | NULL | デフォルト | 説明 |
|--------|-----|------|----------|------|
| id | UUID | NO | uuid_generate_v4() | 主キー |
| project_id | UUID | NO | - | FK: projects |
| name | VARCHAR(255) | NO | - | マッピング名 |
| column_name | VARCHAR(255) | YES | NULL | 対象カラム名 |
| mappings | JSONB | NO | - | マッピング定義 |
| created_at | TIMESTAMP | NO | NOW() | 作成日時 |
| updated_at | TIMESTAMP | NO | NOW() | 更新日時 |
| is_active | BOOLEAN | NO | true | アクティブフラグ |

**mappings JSONB 構造:**
```json
{
  "Tokyo-to": "Tokyo",
  "sp": "Mobile",
  "PC": "Desktop"
}
```

---

## Python データアクセス層

### CleansingDB クラス設計

```python
# backend/cleansing/lib/database.py

from typing import Optional, List, Dict, Any
from datetime import datetime
from supabase import Client
import pandas as pd

class CleansingDB:
    """クレンジングアプリ用DB操作"""

    def __init__(self, client: Client):
        self.client = client

    # ========== Projects ==========

    def create_project(
        self,
        name: str,
        description: str = None,
        settings: dict = None
    ) -> dict:
        """プロジェクト作成"""
        pass

    def get_projects(
        self,
        status: str = "active",
        limit: int = 50
    ) -> List[dict]:
        """プロジェクト一覧"""
        pass

    def get_project(self, project_id: str) -> Optional[dict]:
        """プロジェクト取得"""
        pass

    def update_project(
        self,
        project_id: str,
        **kwargs
    ) -> dict:
        """プロジェクト更新"""
        pass

    def archive_project(self, project_id: str) -> bool:
        """プロジェクトアーカイブ"""
        pass

    # ========== Datasets ==========

    def save_dataset(
        self,
        project_id: str,
        name: str,
        df: pd.DataFrame,
        dataset_type: str = "current",
        file_name: str = None
    ) -> dict:
        """データセット情報保存（メタデータのみ）"""
        pass

    def get_datasets(
        self,
        project_id: str,
        dataset_type: str = None
    ) -> List[dict]:
        """データセット一覧"""
        pass

    def get_dataset(self, dataset_id: str) -> Optional[dict]:
        """データセット取得"""
        pass

    def update_profiling_result(
        self,
        dataset_id: str,
        profiling_result: dict
    ) -> bool:
        """プロファイリング結果更新"""
        pass

    # ========== Recipes ==========

    def save_recipe(
        self,
        project_id: str,
        name: str,
        steps: List[dict],
        description: str = None
    ) -> dict:
        """レシピ保存（自動バージョニング）"""
        pass

    def get_recipes(
        self,
        project_id: str,
        active_only: bool = True
    ) -> List[dict]:
        """レシピ一覧"""
        pass

    def get_recipe(self, recipe_id: str) -> Optional[dict]:
        """レシピ取得"""
        pass

    def get_latest_recipe(
        self,
        project_id: str,
        name: str
    ) -> Optional[dict]:
        """最新バージョンのレシピ取得"""
        pass

    def deactivate_recipe(self, recipe_id: str) -> bool:
        """レシピ非活性化"""
        pass

    # ========== Recipe History ==========

    def record_execution(
        self,
        recipe_id: str,
        dataset_id: str,
        execution_time_ms: int,
        status: str,
        rows_processed: int,
        rows_affected: int,
        errors: List[dict] = None
    ) -> dict:
        """実行履歴記録"""
        pass

    def get_execution_history(
        self,
        recipe_id: str = None,
        project_id: str = None,
        limit: int = 100
    ) -> List[dict]:
        """実行履歴取得"""
        pass

    # ========== Drift Reports ==========

    def save_drift_report(
        self,
        project_id: str,
        current_dataset_id: str,
        reference_dataset_id: str,
        report: dict
    ) -> dict:
        """ドリフトレポート保存"""
        pass

    def get_drift_reports(
        self,
        project_id: str,
        alert_level: str = None
    ) -> List[dict]:
        """ドリフトレポート一覧"""
        pass

    def get_drift_report(self, report_id: str) -> Optional[dict]:
        """ドリフトレポート取得"""
        pass

    # ========== Mappings ==========

    def save_mapping(
        self,
        project_id: str,
        name: str,
        column_name: str,
        mappings: dict
    ) -> dict:
        """マッピング保存（upsert）"""
        pass

    def get_mappings(
        self,
        project_id: str,
        column_name: str = None
    ) -> List[dict]:
        """マッピング一覧"""
        pass

    def delete_mapping(self, mapping_id: str) -> bool:
        """マッピング削除"""
        pass
```

---

## ヘルパー関数

### df_to_metadata

DataFrameからメタデータを抽出する関数。

```python
def df_to_metadata(df: pd.DataFrame, file_name: str = None) -> dict:
    """DataFrameからデータセットメタデータを生成"""
    columns_info = []
    for col in df.columns:
        col_info = {
            "name": col,
            "dtype": str(df[col].dtype),
            "null_count": int(df[col].isnull().sum()),
            "null_percent": float(df[col].isnull().mean() * 100),
            "unique_count": int(df[col].nunique()),
            "sample_values": df[col].dropna().head(5).tolist()
        }
        columns_info.append(col_info)

    # 統計量
    statistics = {
        "numeric": {},
        "categorical": {}
    }

    for col in df.select_dtypes(include=['number']).columns:
        statistics["numeric"][col] = {
            "mean": float(df[col].mean()),
            "std": float(df[col].std()),
            "min": float(df[col].min()),
            "max": float(df[col].max())
        }

    for col in df.select_dtypes(include=['object', 'category']).columns:
        statistics["categorical"][col] = df[col].value_counts().to_dict()

    return {
        "file_name": file_name,
        "row_count": len(df),
        "column_count": len(df.columns),
        "columns_info": columns_info,
        "statistics": statistics
    }
```

---

## RLS (Row Level Security) 設計

将来的に認証機能を追加する場合のRLS設計。

```sql
-- プロジェクトは作成者のみアクセス可能
ALTER TABLE cleansing_projects ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can access own projects"
    ON cleansing_projects
    FOR ALL
    USING (created_by = auth.uid()::text);

-- 子テーブルは親プロジェクトのRLSに依存
-- (project_idを通じてアクセス制御)
```

---

## インデックス戦略

```sql
-- 頻繁な検索パターン用インデックス
CREATE INDEX idx_datasets_project_type ON cleansing_datasets(project_id, dataset_type);
CREATE INDEX idx_recipes_project_active ON cleansing_recipes(project_id, is_active);
CREATE INDEX idx_drift_project_level ON cleansing_drift_reports(project_id, alert_level);
CREATE INDEX idx_history_executed_desc ON cleansing_recipe_history(executed_at DESC);
```

---

## 次のドキュメント

→ [02_TRANSFORMS.md](02_TRANSFORMS.md) - 変換操作仕様
