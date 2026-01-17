# データクレンジングアプリ 実装仕様書

## 概要

AWS Glue DataBrewに類似した、対話的なデータクレンジングアプリケーションを構築する。

**コアコンセプト:**
1. **可視化（プロファイリング）** - データの現状を即座に把握
2. **ノーコード変換レシピ** - 操作を記録し、再現可能にする
3. **ドリフト検出** - 前年データとの差異を自動検出

---

## 実装チェックリスト

### Phase 1: MVP（最小限の価値提供）

#### 1.1 プロジェクト基盤
- [ ] `cleansing/` ディレクトリ構造の作成
- [ ] 依存パッケージの追加（requirements.txt）
  - [ ] ydata-profiling
  - [ ] streamlit-aggrid
  - [ ] plotly
- [ ] 基本的なStreamlitアプリ骨格

#### 1.2 データ読み込み
- [ ] CSVファイルアップロード機能
- [ ] サンプルデータ読み込み機能
- [ ] データのセッション状態管理
- [ ] 複数ファイルの比較読み込み（今年/昨年）

#### 1.3 Overview（プロファイリング）タブ
- [ ] ydata-profiling レポート埋め込み
- [ ] 基本統計量の表示
- [ ] 欠損値の可視化
- [ ] カテゴリ変数の分布表示

#### 1.4 Cleaning Workspace タブ
- [ ] AgGridによるデータ表示
- [ ] 基本変換操作
  - [ ] 値の置換（Replace）
  - [ ] 欠損値埋め（FillNA）
  - [ ] 列の削除（Drop Column）
  - [ ] 型変換（Type Cast）
- [ ] 操作履歴（レシピ）の記録
- [ ] 操作のUndo機能

#### 1.5 Export タブ
- [ ] クレンジング済みCSVダウンロード
- [ ] レシピJSON/YAMLダウンロード
- [ ] 処理サマリーレポート

---

### Phase 2: ドリフト検出機能

#### 2.1 ラベル変化検出
- [ ] 新規ラベル検出（差集合）
- [ ] 消失ラベル検出
- [ ] ラベル名の類似度チェック（typo検出）
- [ ] マッピングテーブル作成UI

#### 2.2 分布変化検出
- [ ] 構成比の変化率計算
- [ ] PSI（Population Stability Index）計算
- [ ] カイ二乗検定
- [ ] 変化のビジュアル比較（棒グラフ/ヒートマップ）

#### 2.3 アラート機能
- [ ] 閾値設定UI
- [ ] 警告レベルの定義（Info/Warning/Critical）
- [ ] 問題箇所のハイライト表示

---

### Phase 3: 高度な変換機能

#### 3.1 条件付き変換
- [ ] 条件式ビルダーUI
- [ ] 複合条件（AND/OR）
- [ ] 正規表現による置換

#### 3.2 データ結合
- [ ] マスタデータとのJoin
- [ ] Lookup変換
- [ ] 外部参照による検証

#### 3.3 集約・派生列
- [ ] GroupBy集約
- [ ] 計算列の追加
- [ ] 日付操作（年/月/四半期抽出）

---

### Phase 4: 永続化・自動化

#### 4.1 レシピ管理
- [ ] Supabaseへのレシピ保存
- [ ] レシピのバージョン管理
- [ ] レシピの共有機能

#### 4.2 バッチ処理
- [ ] レシピの自動適用機能
- [ ] S3連携（入力/出力）
- [ ] スケジュール実行（将来的にAWS Lambda等）

---

## 技術選択リスト

### データグリッド選択

| オプション | メリット | デメリット | 推奨度 |
|-----------|---------|-----------|--------|
| **streamlit-aggrid** | 高機能、フィルタ/ソート/編集対応 | 依存関係が複雑 | ⭐⭐⭐ |

---

### プロファイリングライブラリ選択

| オプション | メリット | デメリット | 推奨度 |
|-----------|---------|-----------|--------|
| **ydata-profiling** | 詳細レポート、HTML出力 | 大規模データで遅い | ⭐⭐⭐ |

**推奨:** `ydata-profiling` をベースに、ミニマルモードで高速化

---

### ドリフト検出ライブラリ選択

| オプション | メリット | デメリット | 推奨度 |
|-----------|---------|-----------|--------|
| **Evidently AI** | ドリフト特化、可視化優秀 | 学習コスト | ⭐⭐⭐ |
| 自作（scipy.stats） | 軽量、カスタマイズ自由 | 開発コスト | ⭐⭐ |

**推奨:** `evidently AI` 導入し、必要に応じて出力をカスタム

---

### バックエンド選択（大規模データ対応）
supabase DBで読み書き


---

## ディレクトリ構造案

```
backend/
├── cleansing/
│   ├── __init__.py
│   ├── app.py              # メインアプリ
│   ├── lib/
│   │   ├── __init__.py
│   │   ├── profiling.py    # プロファイリング機能
│   │   ├── transforms.py   # 変換操作
│   │   ├── recipe.py       # レシピ管理
│   │   ├── drift.py        # ドリフト検出
│   │   └── export.py       # エクスポート機能
│   └── views/
│       ├── __init__.py
│       ├── overview.py     # Overviewタブ
│       ├── workspace.py    # Cleaning Workspaceタブ
│       ├── drift.py        # ドリフト検出タブ
│       └── export.py       # Exportタブ
```

---

## レシピJSON形式（案）

```json
{
  "version": "1.0",
  "created_at": "2024-01-15T10:30:00Z",
  "source_file": "sales_2024.csv",
  "steps": [
    {
      "id": 1,
      "action": "replace",
      "column": "gender",
      "params": {
        "old": "M",
        "new": "Male"
      }
    },
    {
      "id": 2,
      "action": "fillna",
      "column": "age",
      "params": {
        "method": "median"
      }
    },
    {
      "id": 3,
      "action": "drop_column",
      "column": "unused_col",
      "params": {}
    },
    {
      "id": 4,
      "action": "filter",
      "params": {
        "condition": "age >= 18"
      }
    }
  ],
  "output_columns": ["id", "name", "gender", "age", "category"]
}
```

---

---

## Supabase データベース設計

### テーブル構成

#### 1. `cleansing_projects` - プロジェクト管理

```sql
CREATE TABLE cleansing_projects (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    description TEXT,
    created_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    status VARCHAR(50) DEFAULT 'active',  -- active, archived
    settings JSONB DEFAULT '{}'
);

-- インデックス
CREATE INDEX idx_projects_created_by ON cleansing_projects(created_by);
CREATE INDEX idx_projects_status ON cleansing_projects(status);
```

#### 2. `cleansing_datasets` - データセット情報

```sql
CREATE TABLE cleansing_datasets (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID REFERENCES cleansing_projects(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    file_name VARCHAR(255),
    file_size BIGINT,
    row_count INTEGER,
    column_count INTEGER,
    columns_info JSONB,  -- [{name, dtype, null_count, unique_count}]
    upload_at TIMESTAMP DEFAULT NOW(),
    dataset_type VARCHAR(50) DEFAULT 'current',  -- current, reference (前年データ等)

    -- メタデータ
    profiling_result JSONB,  -- プロファイリング結果のキャッシュ
    statistics JSONB         -- 基本統計量
);

-- インデックス
CREATE INDEX idx_datasets_project ON cleansing_datasets(project_id);
CREATE INDEX idx_datasets_type ON cleansing_datasets(dataset_type);
```

#### 3. `cleansing_recipes` - 変換レシピ

```sql
CREATE TABLE cleansing_recipes (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID REFERENCES cleansing_projects(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    version INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT true,

    -- レシピ内容
    steps JSONB NOT NULL DEFAULT '[]',

    -- メタデータ
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    created_by VARCHAR(100),

    -- 適用履歴
    last_applied_at TIMESTAMP,
    apply_count INTEGER DEFAULT 0
);

-- インデックス
CREATE INDEX idx_recipes_project ON cleansing_recipes(project_id);
CREATE INDEX idx_recipes_active ON cleansing_recipes(is_active);

-- バージョン管理用のユニーク制約
CREATE UNIQUE INDEX idx_recipes_version ON cleansing_recipes(project_id, name, version);
```

#### 4. `cleansing_recipe_history` - レシピ実行履歴

```sql
CREATE TABLE cleansing_recipe_history (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    recipe_id UUID REFERENCES cleansing_recipes(id) ON DELETE CASCADE,
    dataset_id UUID REFERENCES cleansing_datasets(id) ON DELETE SET NULL,

    -- 実行情報
    executed_at TIMESTAMP DEFAULT NOW(),
    execution_time_ms INTEGER,
    status VARCHAR(50),  -- success, failed, partial

    -- 結果
    rows_processed INTEGER,
    rows_affected INTEGER,
    errors JSONB,

    -- 出力
    output_file_path TEXT,
    output_statistics JSONB
);

-- インデックス
CREATE INDEX idx_history_recipe ON cleansing_recipe_history(recipe_id);
CREATE INDEX idx_history_executed ON cleansing_recipe_history(executed_at);
```

#### 5. `cleansing_drift_reports` - ドリフト検出結果

```sql
CREATE TABLE cleansing_drift_reports (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID REFERENCES cleansing_projects(id) ON DELETE CASCADE,
    current_dataset_id UUID REFERENCES cleansing_datasets(id),
    reference_dataset_id UUID REFERENCES cleansing_datasets(id),

    -- 検出結果
    created_at TIMESTAMP DEFAULT NOW(),
    overall_drift_score FLOAT,
    column_reports JSONB,  -- 列ごとの詳細
    new_labels JSONB,      -- 新規ラベル
    missing_labels JSONB,  -- 消失ラベル
    distribution_changes JSONB,  -- 分布変化

    -- アラート
    alert_level VARCHAR(20),  -- info, warning, critical
    alerts JSONB
);

-- インデックス
CREATE INDEX idx_drift_project ON cleansing_drift_reports(project_id);
CREATE INDEX idx_drift_alert ON cleansing_drift_reports(alert_level);
```

#### 6. `cleansing_mappings` - マッピングテーブル（ラベル変換用）

```sql
CREATE TABLE cleansing_mappings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID REFERENCES cleansing_projects(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    column_name VARCHAR(255),

    -- マッピング定義
    mappings JSONB NOT NULL,  -- {"old_value": "new_value", ...}

    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    is_active BOOLEAN DEFAULT true
);

-- インデックス
CREATE INDEX idx_mappings_project ON cleansing_mappings(project_id);
CREATE INDEX idx_mappings_column ON cleansing_mappings(column_name);
```

---

### Supabase マイグレーション

```sql
-- migrations/003_create_cleansing_tables.sql

-- Enable UUID extension if not exists
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Projects
CREATE TABLE IF NOT EXISTS cleansing_projects (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    description TEXT,
    created_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    status VARCHAR(50) DEFAULT 'active',
    settings JSONB DEFAULT '{}'
);

-- Datasets
CREATE TABLE IF NOT EXISTS cleansing_datasets (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID REFERENCES cleansing_projects(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    file_name VARCHAR(255),
    file_size BIGINT,
    row_count INTEGER,
    column_count INTEGER,
    columns_info JSONB,
    upload_at TIMESTAMP DEFAULT NOW(),
    dataset_type VARCHAR(50) DEFAULT 'current',
    profiling_result JSONB,
    statistics JSONB
);

-- Recipes
CREATE TABLE IF NOT EXISTS cleansing_recipes (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID REFERENCES cleansing_projects(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    version INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT true,
    steps JSONB NOT NULL DEFAULT '[]',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    created_by VARCHAR(100),
    last_applied_at TIMESTAMP,
    apply_count INTEGER DEFAULT 0
);

-- Recipe History
CREATE TABLE IF NOT EXISTS cleansing_recipe_history (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    recipe_id UUID REFERENCES cleansing_recipes(id) ON DELETE CASCADE,
    dataset_id UUID REFERENCES cleansing_datasets(id) ON DELETE SET NULL,
    executed_at TIMESTAMP DEFAULT NOW(),
    execution_time_ms INTEGER,
    status VARCHAR(50),
    rows_processed INTEGER,
    rows_affected INTEGER,
    errors JSONB,
    output_file_path TEXT,
    output_statistics JSONB
);

-- Drift Reports
CREATE TABLE IF NOT EXISTS cleansing_drift_reports (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID REFERENCES cleansing_projects(id) ON DELETE CASCADE,
    current_dataset_id UUID REFERENCES cleansing_datasets(id),
    reference_dataset_id UUID REFERENCES cleansing_datasets(id),
    created_at TIMESTAMP DEFAULT NOW(),
    overall_drift_score FLOAT,
    column_reports JSONB,
    new_labels JSONB,
    missing_labels JSONB,
    distribution_changes JSONB,
    alert_level VARCHAR(20),
    alerts JSONB
);

-- Mappings
CREATE TABLE IF NOT EXISTS cleansing_mappings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID REFERENCES cleansing_projects(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    column_name VARCHAR(255),
    mappings JSONB NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    is_active BOOLEAN DEFAULT true
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_datasets_project ON cleansing_datasets(project_id);
CREATE INDEX IF NOT EXISTS idx_recipes_project ON cleansing_recipes(project_id);
CREATE INDEX IF NOT EXISTS idx_history_recipe ON cleansing_recipe_history(recipe_id);
CREATE INDEX IF NOT EXISTS idx_drift_project ON cleansing_drift_reports(project_id);
CREATE INDEX IF NOT EXISTS idx_mappings_project ON cleansing_mappings(project_id);
```

---

## Python データアクセス層

### lib/database.py への追加

```python
# cleansing用のデータベース操作

from typing import Optional, List
from datetime import datetime
import json

class CleansingDB:
    """クレンジングアプリ用のDB操作クラス"""

    def __init__(self, supabase_client):
        self.client = supabase_client

    # ========== Projects ==========

    def create_project(self, name: str, description: str = None) -> dict:
        """新規プロジェクト作成"""
        data = {
            "name": name,
            "description": description,
            "created_at": datetime.now().isoformat()
        }
        result = self.client.table("cleansing_projects").insert(data).execute()
        return result.data[0] if result.data else None

    def get_projects(self, status: str = "active") -> List[dict]:
        """プロジェクト一覧取得"""
        result = self.client.table("cleansing_projects")\
            .select("*")\
            .eq("status", status)\
            .order("updated_at", desc=True)\
            .execute()
        return result.data

    def get_project(self, project_id: str) -> Optional[dict]:
        """プロジェクト詳細取得"""
        result = self.client.table("cleansing_projects")\
            .select("*")\
            .eq("id", project_id)\
            .single()\
            .execute()
        return result.data

    # ========== Recipes ==========

    def save_recipe(self, project_id: str, name: str, steps: list,
                    description: str = None) -> dict:
        """レシピ保存"""
        # 既存レシピのバージョンを確認
        existing = self.client.table("cleansing_recipes")\
            .select("version")\
            .eq("project_id", project_id)\
            .eq("name", name)\
            .order("version", desc=True)\
            .limit(1)\
            .execute()

        version = 1
        if existing.data:
            version = existing.data[0]["version"] + 1

        data = {
            "project_id": project_id,
            "name": name,
            "description": description,
            "version": version,
            "steps": steps,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        }
        result = self.client.table("cleansing_recipes").insert(data).execute()
        return result.data[0] if result.data else None

    def get_recipes(self, project_id: str, active_only: bool = True) -> List[dict]:
        """レシピ一覧取得"""
        query = self.client.table("cleansing_recipes")\
            .select("*")\
            .eq("project_id", project_id)

        if active_only:
            query = query.eq("is_active", True)

        result = query.order("updated_at", desc=True).execute()
        return result.data

    def get_recipe(self, recipe_id: str) -> Optional[dict]:
        """レシピ詳細取得"""
        result = self.client.table("cleansing_recipes")\
            .select("*")\
            .eq("id", recipe_id)\
            .single()\
            .execute()
        return result.data

    def apply_recipe(self, recipe_id: str, dataset_id: str,
                     rows_processed: int, rows_affected: int,
                     execution_time_ms: int, status: str = "success",
                     errors: list = None) -> dict:
        """レシピ適用履歴を記録"""
        # 履歴追加
        history_data = {
            "recipe_id": recipe_id,
            "dataset_id": dataset_id,
            "executed_at": datetime.now().isoformat(),
            "execution_time_ms": execution_time_ms,
            "status": status,
            "rows_processed": rows_processed,
            "rows_affected": rows_affected,
            "errors": errors
        }
        self.client.table("cleansing_recipe_history").insert(history_data).execute()

        # レシピの適用カウント更新
        self.client.table("cleansing_recipes")\
            .update({
                "last_applied_at": datetime.now().isoformat(),
                "apply_count": self.client.rpc("increment_apply_count", {"recipe_id": recipe_id})
            })\
            .eq("id", recipe_id)\
            .execute()

        return history_data

    # ========== Datasets ==========

    def save_dataset_info(self, project_id: str, name: str,
                          df_info: dict, dataset_type: str = "current") -> dict:
        """データセット情報保存"""
        data = {
            "project_id": project_id,
            "name": name,
            "file_name": df_info.get("file_name"),
            "row_count": df_info.get("row_count"),
            "column_count": df_info.get("column_count"),
            "columns_info": df_info.get("columns_info"),
            "statistics": df_info.get("statistics"),
            "dataset_type": dataset_type,
            "upload_at": datetime.now().isoformat()
        }
        result = self.client.table("cleansing_datasets").insert(data).execute()
        return result.data[0] if result.data else None

    # ========== Drift Reports ==========

    def save_drift_report(self, project_id: str, current_dataset_id: str,
                          reference_dataset_id: str, report: dict) -> dict:
        """ドリフトレポート保存"""
        data = {
            "project_id": project_id,
            "current_dataset_id": current_dataset_id,
            "reference_dataset_id": reference_dataset_id,
            "overall_drift_score": report.get("overall_score"),
            "column_reports": report.get("column_reports"),
            "new_labels": report.get("new_labels"),
            "missing_labels": report.get("missing_labels"),
            "distribution_changes": report.get("distribution_changes"),
            "alert_level": report.get("alert_level", "info"),
            "alerts": report.get("alerts"),
            "created_at": datetime.now().isoformat()
        }
        result = self.client.table("cleansing_drift_reports").insert(data).execute()
        return result.data[0] if result.data else None

    # ========== Mappings ==========

    def save_mapping(self, project_id: str, name: str,
                     column_name: str, mappings: dict) -> dict:
        """マッピング保存"""
        data = {
            "project_id": project_id,
            "name": name,
            "column_name": column_name,
            "mappings": mappings,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        }
        result = self.client.table("cleansing_mappings")\
            .upsert(data, on_conflict="project_id,name")\
            .execute()
        return result.data[0] if result.data else None

    def get_mappings(self, project_id: str, column_name: str = None) -> List[dict]:
        """マッピング取得"""
        query = self.client.table("cleansing_mappings")\
            .select("*")\
            .eq("project_id", project_id)\
            .eq("is_active", True)

        if column_name:
            query = query.eq("column_name", column_name)

        result = query.execute()
        return result.data
```

---

## セッション状態設計

```python
# Streamlit session_state の構造

st.session_state = {
    # 現在のプロジェクト
    "cleansing_project_id": "uuid",
    "cleansing_project": {...},

    # データセット
    "cleansing_df": pd.DataFrame,           # 現在のデータ
    "cleansing_df_original": pd.DataFrame,  # 元データ（Undo用）
    "cleansing_df_reference": pd.DataFrame, # 参照データ（ドリフト検出用）

    # レシピ（操作履歴）
    "cleansing_recipe_steps": [
        {"id": 1, "action": "replace", "column": "...", "params": {...}},
        {"id": 2, "action": "fillna", ...},
    ],
    "cleansing_recipe_cursor": 3,  # 現在のステップ位置（Undo/Redo用）

    # UI状態
    "cleansing_selected_columns": [],
    "cleansing_active_tab": "overview",

    # キャッシュ
    "cleansing_profile_cache": {...},
    "cleansing_drift_cache": {...},
}
```

---

## 次のアクション

1. **Phase 1 MVP の実装開始**
   - 基本的なファイル構造の作成
   - CSVアップロード + データ表示
   - 基本変換（Replace, FillNA）
   - レシピ記録機能

2. **技術検証**
   - ydata-profiling のパフォーマンス検証
   - st.data_editor の編集機能確認

3. **UI/UXデザイン**
   - サイドバー構成の決定
   - タブ構成の最終化

4. **Supabaseセットアップ**
   - マイグレーションファイル作成
   - CleansingDBクラス実装

--- 


# 想定しているデータ

以下のようなデータが時系列的に数十年ある想定

「分布の変化（ドリフト）」と「ラベリングのゆらぎ（汚いデータ）」の両方を検証できる、**Pythonで生成可能なサンプルデータ**を用意しました。

このコードを実行すると、きれいな基準データ（2024年版）と、問題だらけの今年データ（2025年版）の2つのCSVが生成されます。Streamlitなどのテストに使ってください。

### シナリオ：ECサイトの年次ユーザー利用履歴

* **2024年データ:** きれいに整備されている（基準）。
* **2025年データ:** システム改修や入力ミスのせいで、定義が変わったり分布が崩れている。

### サンプル生成コード

```python
import pandas as pd
import numpy as np
import random

# 再現性のためシード固定
np.random.seed(42)

# --- 1. 2024年データ (基準: Reference) ---
# きれいなデータセット
rows_2024 = 1000
data_2024 = {
    'user_id': range(1, rows_2024 + 1),
    'pref': np.random.choice(['Tokyo', 'Osaka', 'Aichi', 'Fukuoka'], rows_2024, p=[0.4, 0.3, 0.2, 0.1]),
    'device': np.random.choice(['Desktop', 'Mobile', 'Tablet'], rows_2024, p=[0.5, 0.4, 0.1]),
    'plan': np.random.choice(['Free', 'Basic', 'Pro'], rows_2024, p=[0.6, 0.3, 0.1]),
    'year': 2024
}
df_2024 = pd.DataFrame(data_2024)


# --- 2. 2025年データ (今年: Current) ---
# 問題（ドリフト、汚れ）を含んだデータセット
rows_2025 = 1200
data_2025 = {
    'user_id': range(rows_2024 + 1, rows_2024 + rows_2025 + 1),
    
    # 【問題1: ラベル定義の勝手な変更 + 新規出現】
    # 'Tokyo' -> 'Tokyo-to' に変化
    # 'Hokkaido' が新しく出現
    'pref': np.random.choice(['Tokyo-to', 'Osaka', 'Aichi', 'Fukuoka', 'Hokkaido'], rows_2025, p=[0.35, 0.3, 0.2, 0.1, 0.05]),
    
    # 【問題2: 表記ゆれ（ダーティデータ）】
    # 'Mobile' と 'sp' (Smartphone) が混在
    # 'Desktop' と 'PC' が混在
    'device': np.random.choice(['Desktop', 'PC', 'Mobile', 'sp', 'Tablet'], rows_2025, p=[0.2, 0.2, 0.2, 0.3, 0.1]),
    
    # 【問題3: 分布の大幅な変化 (Drift)】
    # Freeプランが減って、なぜかProプランが異常に増えている（キャンペーンの影響？バグ？）
    # 2024年: Free 60% -> 2025年: Free 10%
    'plan': np.random.choice(['Free', 'Basic', 'Pro'], rows_2025, p=[0.1, 0.2, 0.7]),
    
    'year': 2025
}
df_2025 = pd.DataFrame(data_2025)

# CSVとして保存
df_2024.to_csv('data_2024_reference.csv', index=False)
df_2025.to_csv('data_2025_dirty.csv', index=False)

print("サンプルデータ生成完了:")
print("1. data_2024_reference.csv (基準データ)")
print("2. data_2025_dirty.csv (汚いデータ)")

```

---

### このデータに含まれている「検出すべき異常」

自作アプリでこのデータを読み込んだ際、以下のポイントが検出できれば成功です。

#### 1. カテゴリ変数のラベリング変化（`pref` カラム）

* **期待:** `Tokyo` が消滅し、未知のラベル `Tokyo-to` が大量発生していることを警告する。
* **期待:** 新しいエリア `Hokkaido` が出現したことを「新規カテゴリ」として検出する。

#### 2. ダーティデータ・表記ゆれ（`device` カラム）

* **期待:** `Mobile` という既存ラベルに加え、意味が同じはずの `sp` というラベルが混在している。
* **期待:** 同様に `Desktop` と `PC` が分かれてしまっている。これらをマージする必要があることに気づかせる。

#### 3. 分布の急激な変化（`plan` カラム）

* **期待:** ラベル自体（Free, Basic, Pro）は変わっていないが、比率が劇的に変わっている。
* 2024年: Free (60%)
* 2025年: Free (10%)

* **判定:** カイ二乗検定やPSI（Population Stability Index）などで「Drift Detected」のアラートを出す。

#### 4. 欠損値保管
    どのようなFillの仕方をすべきか判断

このデータをPandasなどで読み込んで、`value_counts()` などを比較してみると、アプリに必要な機能がイメージしやすくなると思います。