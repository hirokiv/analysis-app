# Loan Ratebook Optimization API設計

ローン・プライシング最適化システムにおけるAPI設計仕様書です。
先に実装した共通API基盤（`/api/datasets`, `/api/models`）を活用しつつ、ローン特有のエンドポイントを追加します。

---

## 1. API概要

### 1.1 目的

| 目的 | 説明 |
|------|------|
| データパイプライン | 申込履歴・パフォーマンスデータの一元管理 |
| モデル管理 | 需要モデル・リスクモデルのバージョン管理 |
| レートブック管理 | 現行/最適化後のレートブック保存・比較 |
| 最適化実行 | 設定に基づく最適化実行と結果保存 |

### 1.2 エンドポイント一覧

```
/api/loan/
├── datasets/              # ローンデータセット
│   ├── quotes/           # 申込・見積履歴
│   └── performance/      # パフォーマンスデータ
├── models/               # ローンモデル
│   ├── demand/           # 需要モデル（Take-up予測）
│   └── risk/             # リスクモデル（PD/LGD）
├── ratebooks/            # レートブック
│   ├── current/          # 現行レートブック
│   └── optimized/        # 最適化済みレートブック
└── optimization/         # 最適化実行
    ├── runs/             # 最適化実行履歴
    └── scenarios/        # シナリオ設定
```

---

## 2. データセット API

### 2.1 申込・見積履歴 (Quotes)

過去のオファーと成約/辞退結果を管理。需要モデルの学習データとして使用。

#### POST /api/loan/datasets/quotes

**Request:**
```
Content-Type: multipart/form-data

file: <CSV/Parquet>
name: string
description: string (optional)
```

**Required Columns:**
| カラム | 型 | 説明 |
|--------|-----|------|
| application_id | string | 申込ID |
| credit_score | integer | 信用スコア (300-850) |
| annual_income | float | 年収 |
| dti_ratio | float | 返済負担率 |
| loan_amount | float | 借入希望額 |
| loan_term | integer | 期間（月数） |
| loan_purpose | string | 資金使途 |
| offered_rate | float | 提示金利 |
| is_taken | binary | 成約フラグ (0/1) |

**Response:**
```json
{
    "id": "uuid",
    "name": "quotes_2024q1",
    "data_type": "quotes",
    "row_count": 50000,
    "column_names": ["application_id", "credit_score", ...],
    "statistics": {
        "take_up_rate": 0.35,
        "avg_offered_rate": 0.085,
        "credit_score_range": [450, 820]
    },
    "created_at": "2024-01-20T12:00:00Z"
}
```

#### GET /api/loan/datasets/quotes

**Query Parameters:**
| パラメータ | 型 | 説明 |
|------------|-----|------|
| date_from | date | 期間開始 |
| date_to | date | 期間終了 |
| min_samples | integer | 最小サンプル数 |

---

### 2.2 パフォーマンスデータ (Performance)

成約後の返済状況。リスクモデル（PD/LGD）の学習データ。

#### POST /api/loan/datasets/performance

**Required Columns:**
| カラム | 型 | 説明 |
|--------|-----|------|
| application_id | string | 申込ID（quotes と結合キー） |
| default_flag | binary | デフォルトフラグ (0/1) |
| loss_amount | float | 損失額（デフォルト時のみ） |
| months_on_book | integer | 経過月数 |

**Response:**
```json
{
    "id": "uuid",
    "name": "performance_2024q1",
    "data_type": "performance",
    "row_count": 17500,
    "statistics": {
        "default_rate": 0.032,
        "avg_lgd": 0.58,
        "avg_months_on_book": 18
    },
    "linked_quotes_id": "uuid",
    "created_at": "2024-01-20T12:00:00Z"
}
```

---

## 3. モデル API

### 3.1 需要モデル (Demand Model)

金利に対する成約率（Take-up Rate）を予測するモデル。

#### POST /api/loan/models/demand

**Request:**
```
Content-Type: multipart/form-data

file: <joblib>           # シリアライズされたモデル
name: string
model_class: "logistic_regression" | "lightgbm" | "xgboost"
features: JSON string    # 使用特徴量
elasticity_summary: JSON # 価格弾力性サマリ
training_dataset_id: uuid
```

**elasticity_summary の例:**
```json
{
    "global_coefficient": -18.5,
    "by_purpose": {
        "Consolidation": -25.2,
        "HomeImp": -17.8,
        "Medical": -9.3,
        "MajorPurchase": -21.0
    }
}
```

**Response:**
```json
{
    "id": "uuid",
    "name": "demand_model_v2",
    "model_type": "demand",
    "model_class": "logistic_regression",
    "features": ["offered_rate", "credit_score", "loan_purpose", ...],
    "metrics": {
        "auc": 0.78,
        "log_loss": 0.42,
        "lift_at_10pct": 2.3
    },
    "elasticity_summary": {...},
    "training_dataset_id": "uuid",
    "created_at": "2024-01-20T12:00:00Z"
}
```

---

### 3.2 リスクモデル (Risk Model)

デフォルト確率（PD）およびデフォルト時損失率（LGD）を予測。

#### POST /api/loan/models/risk

**Request:**
```
Content-Type: multipart/form-data

file: <joblib>
name: string
risk_type: "pd" | "lgd" | "combined"
model_class: "logistic_regression" | "lightgbm"
features: JSON string
training_dataset_id: uuid
```

**Response:**
```json
{
    "id": "uuid",
    "name": "pd_model_v3",
    "model_type": "risk",
    "risk_type": "pd",
    "model_class": "lightgbm",
    "features": ["credit_score", "dti_ratio", "loan_amount", ...],
    "metrics": {
        "auc": 0.82,
        "gini": 0.64,
        "ks_statistic": 0.45
    },
    "training_dataset_id": "uuid",
    "created_at": "2024-01-20T12:00:00Z"
}
```

#### GET /api/loan/models/risk/{id}/calibration

モデルのキャリブレーション状態を取得。

**Response:**
```json
{
    "model_id": "uuid",
    "calibration_date": "2024-01-20",
    "actual_vs_expected": {
        "decile_1": {"predicted": 0.005, "actual": 0.006},
        "decile_2": {"predicted": 0.012, "actual": 0.011},
        ...
    },
    "hosmer_lemeshow_pvalue": 0.34,
    "needs_recalibration": false
}
```

---

## 4. レートブック API

### 4.1 現行レートブック

現在運用中のレートブック定義。

#### POST /api/loan/ratebooks/current

**Request:**
```json
{
    "name": "ratebook_2024q1",
    "effective_date": "2024-01-01",
    "base_rate": 0.05,
    "segments": [
        {
            "segment_id": "A1",
            "conditions": {
                "credit_score_min": 750,
                "credit_score_max": 850,
                "dti_max": 0.3
            },
            "rate_adjustment": 0.0,
            "final_rate": 0.05
        },
        {
            "segment_id": "B1",
            "conditions": {
                "credit_score_min": 700,
                "credit_score_max": 749,
                "dti_max": 0.35
            },
            "rate_adjustment": 0.02,
            "final_rate": 0.07
        }
    ],
    "constraints": {
        "min_rate": 0.03,
        "max_rate": 0.15,
        "usury_cap": 0.20
    }
}
```

**Response:**
```json
{
    "id": "uuid",
    "name": "ratebook_2024q1",
    "version": 1,
    "status": "active",
    "effective_date": "2024-01-01",
    "segment_count": 12,
    "created_at": "2024-01-20T12:00:00Z"
}
```

#### GET /api/loan/ratebooks/current/{id}/lookup

レートブックルックアップ（金利照会）。

**Query Parameters:**
```
credit_score=720&dti_ratio=0.28&loan_purpose=HomeImp&loan_amount=3000000
```

**Response:**
```json
{
    "segment_id": "B2",
    "base_rate": 0.05,
    "risk_premium": 0.025,
    "final_rate": 0.075,
    "floor_rate": 0.065,
    "ceiling_rate": 0.095,
    "decision": "approve",
    "explanation": {
        "risk_factors": ["dti_ratio above average"],
        "rate_drivers": ["credit_score in good range", "loan_purpose standard"]
    }
}
```

---

### 4.2 最適化済みレートブック

最適化エンジンによって生成されたレートブック。

#### GET /api/loan/ratebooks/optimized

**Query Parameters:**
| パラメータ | 型 | 説明 |
|------------|-----|------|
| optimization_run_id | uuid | 最適化実行ID |
| scenario | string | シナリオ名 |

**Response:**
```json
{
    "id": "uuid",
    "optimization_run_id": "uuid",
    "name": "optimized_ratebook_profit_max",
    "base_ratebook_id": "uuid",
    "coefficients": [
        {
            "segment_id": "A1",
            "current_rate": 0.05,
            "optimized_rate": 0.052,
            "delta": 0.002,
            "expected_impact": {
                "volume_change": -0.03,
                "profit_change": 0.08
            }
        }
    ],
    "aggregate_impact": {
        "total_volume_change": -0.02,
        "total_profit_change": 0.12,
        "expected_default_rate_change": -0.001
    },
    "created_at": "2024-01-20T12:00:00Z"
}
```

#### POST /api/loan/ratebooks/optimized/{id}/promote

最適化レートブックを現行レートブックとして採用。

**Request:**
```json
{
    "effective_date": "2024-02-01",
    "approval_note": "Approved by Risk Committee 2024-01-25"
}
```

---

## 5. 最適化 API

### 5.1 最適化実行

#### POST /api/loan/optimization/runs

**Request:**
```json
{
    "name": "optimization_2024q1_profit",
    "demand_model_id": "uuid",
    "risk_model_id": "uuid",
    "base_ratebook_id": "uuid",
    "objective": "maximize_profit",
    "constraints": {
        "volume_min": 0.95,
        "rate_delta_max": 0.02,
        "maintain_risk_order": true,
        "usury_cap": 0.15
    },
    "solver_settings": {
        "algorithm": "SLSQP",
        "tolerance": 1e-6,
        "max_iterations": 1000
    }
}
```

**objective オプション:**
| 値 | 説明 |
|----|------|
| `maximize_profit` | 利益最大化（デフォルト） |
| `maximize_volume` | 取扱高最大化（制約: 最低利益） |
| `minimize_risk` | リスク最小化（制約: 最低取扱高） |
| `efficient_frontier` | 効率的フロンティア計算 |

**Response:**
```json
{
    "id": "uuid",
    "name": "optimization_2024q1_profit",
    "status": "running",
    "progress": 0,
    "created_at": "2024-01-20T12:00:00Z"
}
```

#### GET /api/loan/optimization/runs/{id}

**Response:**
```json
{
    "id": "uuid",
    "name": "optimization_2024q1_profit",
    "status": "completed",
    "progress": 100,
    "result": {
        "optimized_ratebook_id": "uuid",
        "solver_info": {
            "iterations": 245,
            "convergence": true,
            "final_objective": 1250000
        },
        "summary": {
            "profit_improvement": 0.12,
            "volume_change": -0.02,
            "segments_changed": 8
        }
    },
    "duration_seconds": 45,
    "completed_at": "2024-01-20T12:01:00Z"
}
```

---

### 5.2 シナリオ分析

複数の制約条件でバッチ実行し、効率的フロンティアを計算。

#### POST /api/loan/optimization/scenarios

**Request:**
```json
{
    "name": "frontier_analysis_2024q1",
    "demand_model_id": "uuid",
    "risk_model_id": "uuid",
    "base_ratebook_id": "uuid",
    "scenarios": [
        {"volume_target": 0.90, "label": "aggressive"},
        {"volume_target": 0.95, "label": "balanced"},
        {"volume_target": 1.00, "label": "conservative"},
        {"volume_target": 1.05, "label": "growth"}
    ]
}
```

**Response:**
```json
{
    "id": "uuid",
    "name": "frontier_analysis_2024q1",
    "status": "completed",
    "frontier": [
        {"volume": 0.90, "profit": 1.15, "risk": 0.031, "label": "aggressive"},
        {"volume": 0.95, "profit": 1.12, "risk": 0.032, "label": "balanced"},
        {"volume": 1.00, "profit": 1.08, "risk": 0.033, "label": "conservative"},
        {"volume": 1.05, "profit": 1.02, "risk": 0.035, "label": "growth"}
    ],
    "recommendation": "balanced",
    "ratebook_ids": {
        "aggressive": "uuid",
        "balanced": "uuid",
        "conservative": "uuid",
        "growth": "uuid"
    }
}
```

---

## 6. Fair Lending API

公正貸付規制への準拠を検証するためのエンドポイント。

#### POST /api/loan/compliance/fair-lending-check

**Request:**
```json
{
    "ratebook_id": "uuid",
    "test_dataset_id": "uuid",
    "protected_attributes": ["gender", "age_group", "zip_code"],
    "threshold": 0.80
}
```

**Response:**
```json
{
    "id": "uuid",
    "ratebook_id": "uuid",
    "status": "pass",
    "results": {
        "gender": {
            "disparate_impact_ratio": 0.95,
            "status": "pass",
            "detail": "Female approval rate / Male approval rate"
        },
        "age_group": {
            "disparate_impact_ratio": 0.88,
            "status": "pass"
        },
        "zip_code": {
            "disparate_impact_ratio": 0.76,
            "status": "warning",
            "flagged_areas": ["12345", "67890"]
        }
    },
    "recommendations": [
        "Review rate adjustments for zip codes 12345, 67890"
    ],
    "created_at": "2024-01-20T12:00:00Z"
}
```

---

## 7. データベース設計（追加テーブル）

既存の `stored_datasets`, `stored_models` に加え、以下を追加。

### 7.1 loan_ratebooks

```sql
CREATE TABLE loan_ratebooks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    version INTEGER DEFAULT 1,
    status TEXT CHECK (status IN ('draft', 'active', 'archived')),
    effective_date DATE,
    base_rate DECIMAL(5,4),
    segments JSONB NOT NULL,
    constraints JSONB,
    parent_ratebook_id UUID REFERENCES loan_ratebooks(id),
    optimization_run_id UUID,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    created_by TEXT
);

CREATE INDEX idx_loan_ratebooks_status ON loan_ratebooks(status);
CREATE INDEX idx_loan_ratebooks_effective ON loan_ratebooks(effective_date);
```

### 7.2 loan_optimization_runs

```sql
CREATE TABLE loan_optimization_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    status TEXT CHECK (status IN ('pending', 'running', 'completed', 'failed')),
    demand_model_id UUID NOT NULL,
    risk_model_id UUID NOT NULL,
    base_ratebook_id UUID NOT NULL,
    objective TEXT NOT NULL,
    constraints JSONB,
    solver_settings JSONB,
    result JSONB,
    duration_seconds INTEGER,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

CREATE INDEX idx_loan_opt_runs_status ON loan_optimization_runs(status);
```

### 7.3 loan_fair_lending_checks

```sql
CREATE TABLE loan_fair_lending_checks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ratebook_id UUID NOT NULL REFERENCES loan_ratebooks(id),
    test_dataset_id UUID NOT NULL,
    protected_attributes JSONB,
    results JSONB,
    status TEXT CHECK (status IN ('pass', 'warning', 'fail')),
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

---

## 8. 実装優先度

### Phase 1: 基盤（必須）
1. `POST/GET /api/loan/datasets/quotes` - 申込データ管理
2. `POST/GET /api/loan/models/demand` - 需要モデル管理
3. `POST/GET /api/loan/models/risk` - リスクモデル管理

### Phase 2: レートブック
4. `POST/GET /api/loan/ratebooks/current` - 現行レートブック
5. `GET /api/loan/ratebooks/current/{id}/lookup` - 金利照会

### Phase 3: 最適化
6. `POST /api/loan/optimization/runs` - 最適化実行
7. `GET /api/loan/ratebooks/optimized` - 最適化結果

### Phase 4: コンプライアンス
8. `POST /api/loan/compliance/fair-lending-check` - 公正貸付検証
9. `POST /api/loan/optimization/scenarios` - シナリオ分析

---

## 9. Python クライアント例

```python
import requests
import pandas as pd
import io

BASE_URL = "http://localhost:8000"

class LoanAPIClient:
    """ローンAPI クライアント"""

    def __init__(self, base_url: str = BASE_URL):
        self.base_url = base_url

    # === データセット ===
    def upload_quotes(self, df: pd.DataFrame, name: str) -> dict:
        """申込履歴データをアップロード"""
        buffer = io.BytesIO()
        df.to_parquet(buffer, index=False)
        buffer.seek(0)

        response = requests.post(
            f"{self.base_url}/api/loan/datasets/quotes",
            files={"file": (f"{name}.parquet", buffer, "application/octet-stream")},
            data={"name": name}
        )
        return response.json()

    # === モデル ===
    def upload_demand_model(self, model, name: str,
                           features: list, elasticity: dict,
                           training_dataset_id: str) -> dict:
        """需要モデルをアップロード"""
        import joblib
        import json

        buffer = io.BytesIO()
        joblib.dump(model, buffer)
        buffer.seek(0)

        response = requests.post(
            f"{self.base_url}/api/loan/models/demand",
            files={"file": (f"{name}.joblib", buffer, "application/octet-stream")},
            data={
                "name": name,
                "model_class": "logistic_regression",
                "features": json.dumps(features),
                "elasticity_summary": json.dumps(elasticity),
                "training_dataset_id": training_dataset_id
            }
        )
        return response.json()

    # === 最適化 ===
    def run_optimization(self, demand_model_id: str,
                        risk_model_id: str,
                        ratebook_id: str,
                        constraints: dict) -> dict:
        """最適化を実行"""
        response = requests.post(
            f"{self.base_url}/api/loan/optimization/runs",
            json={
                "name": f"optimization_{pd.Timestamp.now().strftime('%Y%m%d_%H%M')}",
                "demand_model_id": demand_model_id,
                "risk_model_id": risk_model_id,
                "base_ratebook_id": ratebook_id,
                "objective": "maximize_profit",
                "constraints": constraints
            }
        )
        return response.json()

    def get_optimization_result(self, run_id: str) -> dict:
        """最適化結果を取得"""
        response = requests.get(
            f"{self.base_url}/api/loan/optimization/runs/{run_id}"
        )
        return response.json()


# 使用例
if __name__ == "__main__":
    client = LoanAPIClient()

    # 1. データアップロード
    quotes_df = pd.read_csv("historical_quotes.csv")
    quotes_result = client.upload_quotes(quotes_df, "quotes_2024q1")
    print(f"Quotes uploaded: {quotes_result['id']}")

    # 2. モデルアップロード
    from sklearn.linear_model import LogisticRegression
    demand_model = LogisticRegression()
    # ... モデル学習 ...

    model_result = client.upload_demand_model(
        model=demand_model,
        name="demand_v1",
        features=["offered_rate", "credit_score", "loan_purpose"],
        elasticity={"global_coefficient": -18.5},
        training_dataset_id=quotes_result['id']
    )

    # 3. 最適化実行
    opt_result = client.run_optimization(
        demand_model_id=model_result['id'],
        risk_model_id="risk-model-uuid",
        ratebook_id="current-ratebook-uuid",
        constraints={"volume_min": 0.95, "rate_delta_max": 0.02}
    )
    print(f"Optimization started: {opt_result['id']}")
```

---

## 10. 次のステップ

1. **マイグレーション作成**: `supabase/migrations/006_create_loan_tables.sql`
2. **Repository実装**: `backend/lib/repositories/loan/`
3. **FastAPIルーター**: `backend/app/routers/loan/`
4. **Streamlit UI統合**: データ選択・モデル選択のドロップダウン
