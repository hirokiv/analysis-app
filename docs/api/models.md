# Models API

機械学習モデルの管理（アップロード、ダウンロード、一覧取得、削除）を行うAPIです。

## エンドポイント

| メソッド | パス | 説明 |
|----------|------|------|
| GET | `/api/models` | モデル一覧取得 |
| POST | `/api/models` | モデルアップロード |
| GET | `/api/models/{id}` | メタデータ取得 |
| GET | `/api/models/{id}/download` | モデルダウンロード |
| PATCH | `/api/models/{id}` | メタデータ更新 |
| DELETE | `/api/models/{id}` | モデル削除 |
| GET | `/api/models/by-dataset/{dataset_id}` | データセット別モデル取得 |

---

## GET /api/models

モデル一覧を取得します。

### Query Parameters

| パラメータ | 型 | 必須 | 説明 |
|------------|-----|------|------|
| model_type | string | No | フィルタ: `linear_regression`, `logistic_regression`, etc. |
| task_type | string | No | フィルタ: `regression` または `classification` |
| limit | integer | No | 取得件数（デフォルト: 50, 最大: 100） |
| offset | integer | No | オフセット（デフォルト: 0） |

### Response

```json
{
    "items": [
        {
            "id": "ab942db6-1c54-41b8-9b0d-f21441a05ff7",
            "name": "sales_predictor",
            "model_type": "linear_regression",
            "task_type": "regression",
            "features": ["price", "quantity", "season"],
            "target_column": "sales",
            "metrics": {"r2": 0.95, "mse": 0.01},
            "hyperparameters": {"fit_intercept": true},
            "dataset_id": "8f226a7d-4617-4a55-8887-7ad905f56743",
            "created_at": "2024-01-20T12:00:00Z",
            "created_by": null
        }
    ],
    "total": 50,
    "limit": 50,
    "offset": 0
}
```

### Example

```bash
# 全モデル取得
curl http://localhost:8000/api/models

# 回帰モデルのみ取得
curl "http://localhost:8000/api/models?task_type=regression"

# 線形回帰モデルのみ取得
curl "http://localhost:8000/api/models?model_type=linear_regression"
```

---

## POST /api/models

モデルをアップロードします。

### Request

**Content-Type**: `multipart/form-data`

| フィールド | 型 | 必須 | 説明 |
|------------|-----|------|------|
| file | file | Yes | Joblibでシリアライズされたモデルファイル |
| name | string | Yes | モデル名 |
| model_type | string | Yes | モデル種類（例: `linear_regression`） |
| task_type | string | Yes | `regression` または `classification` |
| features | string | No | 特徴量リスト（JSON形式: `["feature1", "feature2"]`） |
| target_column | string | No | 目的変数名 |
| metrics | string | No | 評価指標（JSON形式: `{"r2": 0.95}`） |
| hyperparameters | string | No | ハイパーパラメータ（JSON形式） |
| dataset_id | uuid | No | 学習に使用したデータセットID |

### Response

```json
{
    "id": "ab942db6-1c54-41b8-9b0d-f21441a05ff7",
    "name": "sales_predictor",
    "model_type": "linear_regression",
    "task_type": "regression",
    "features": ["price", "quantity", "season"],
    "target_column": "sales",
    "metrics": {"r2": 0.95, "mse": 0.01},
    "hyperparameters": {"fit_intercept": true},
    "dataset_id": "8f226a7d-4617-4a55-8887-7ad905f56743",
    "created_at": "2024-01-20T12:00:00Z",
    "created_by": null
}
```

### Example

```bash
curl -X POST http://localhost:8000/api/models \
  -F "file=@model.joblib" \
  -F "name=sales_predictor" \
  -F "model_type=linear_regression" \
  -F "task_type=regression" \
  -F 'features=["price", "quantity", "season"]' \
  -F "target_column=sales" \
  -F 'metrics={"r2": 0.95, "mse": 0.01}'
```

---

## GET /api/models/{id}

モデルのメタデータを取得します。

### Path Parameters

| パラメータ | 型 | 説明 |
|------------|-----|------|
| id | uuid | モデルID |

### Response

```json
{
    "id": "ab942db6-1c54-41b8-9b0d-f21441a05ff7",
    "name": "sales_predictor",
    "model_type": "linear_regression",
    "task_type": "regression",
    "features": ["price", "quantity", "season"],
    "target_column": "sales",
    "metrics": {"r2": 0.95, "mse": 0.01},
    "hyperparameters": {"fit_intercept": true},
    "dataset_id": "8f226a7d-4617-4a55-8887-7ad905f56743",
    "created_at": "2024-01-20T12:00:00Z",
    "created_by": null
}
```

### Example

```bash
curl http://localhost:8000/api/models/ab942db6-1c54-41b8-9b0d-f21441a05ff7
```

---

## GET /api/models/{id}/download

モデルファイルをダウンロードします（Joblib形式）。

### Path Parameters

| パラメータ | 型 | 説明 |
|------------|-----|------|
| id | uuid | モデルID |

### Response

バイナリファイルが返されます。

- **Content-Type**: `application/octet-stream`
- **Content-Disposition**: `attachment; filename={name}.joblib`

### Example

```bash
curl -o model.joblib \
  http://localhost:8000/api/models/ab942db6-1c54-41b8-9b0d-f21441a05ff7/download
```

---

## PATCH /api/models/{id}

モデルのメタデータを更新します。

### Path Parameters

| パラメータ | 型 | 説明 |
|------------|-----|------|
| id | uuid | モデルID |

### Request Body

```json
{
    "name": "new_model_name",
    "metrics": {"r2": 0.96, "mse": 0.009}
}
```

### Response

更新後のメタデータが返されます。

### Example

```bash
curl -X PATCH http://localhost:8000/api/models/ab942db6-1c54-41b8-9b0d-f21441a05ff7 \
  -H "Content-Type: application/json" \
  -d '{"name": "sales_predictor_v2", "metrics": {"r2": 0.96}}'
```

---

## DELETE /api/models/{id}

モデルを削除します（Storageのファイルも削除されます）。

### Path Parameters

| パラメータ | 型 | 説明 |
|------------|-----|------|
| id | uuid | モデルID |

### Response

```json
{
    "message": "Model ab942db6-1c54-41b8-9b0d-f21441a05ff7 deleted"
}
```

### Example

```bash
curl -X DELETE http://localhost:8000/api/models/ab942db6-1c54-41b8-9b0d-f21441a05ff7
```

---

## GET /api/models/by-dataset/{dataset_id}

特定のデータセットで学習されたモデル一覧を取得します。

### Path Parameters

| パラメータ | 型 | 説明 |
|------------|-----|------|
| dataset_id | uuid | データセットID |

### Response

```json
[
    {
        "id": "ab942db6-1c54-41b8-9b0d-f21441a05ff7",
        "name": "sales_predictor",
        "model_type": "linear_regression",
        "task_type": "regression",
        ...
    }
]
```

### Example

```bash
curl http://localhost:8000/api/models/by-dataset/8f226a7d-4617-4a55-8887-7ad905f56743
```

---

## Python クライアント例

```python
import requests
import joblib
import io

BASE_URL = "http://localhost:8000"

# モデルアップロード
def upload_model(model, name: str, model_type: str, task_type: str,
                 features: list, metrics: dict) -> dict:
    buffer = io.BytesIO()
    joblib.dump(model, buffer)
    buffer.seek(0)

    response = requests.post(
        f"{BASE_URL}/api/models",
        files={"file": (f"{name}.joblib", buffer, "application/octet-stream")},
        data={
            "name": name,
            "model_type": model_type,
            "task_type": task_type,
            "features": json.dumps(features),
            "metrics": json.dumps(metrics),
        }
    )
    return response.json()

# モデルダウンロード
def download_model(model_id: str):
    response = requests.get(f"{BASE_URL}/api/models/{model_id}/download")
    return joblib.load(io.BytesIO(response.content))

# 使用例
from sklearn.linear_model import LinearRegression
import numpy as np

# モデル学習
X = np.array([[1], [2], [3], [4], [5]])
y = np.array([2, 4, 6, 8, 10])
model = LinearRegression()
model.fit(X, y)

# アップロード
result = upload_model(
    model=model,
    name="linear_model",
    model_type="linear_regression",
    task_type="regression",
    features=["x"],
    metrics={"r2": model.score(X, y)}
)
print(f"Uploaded: {result['id']}")

# ダウンロード
loaded_model = download_model(result['id'])
print(f"Prediction: {loaded_model.predict([[6]])}")
```

---

## サポートするモデル形式

| 形式 | 拡張子 | 説明 |
|------|--------|------|
| Joblib | `.joblib` | scikit-learn推奨形式（デフォルト） |
| Pickle | `.pkl` | Python標準形式 |

### 対応モデルタイプ

- `linear_regression` - 線形回帰
- `logistic_regression` - ロジスティック回帰
- `lightgbm_regressor` - LightGBM回帰
- `lightgbm_classifier` - LightGBM分類
- その他scikit-learn互換モデル
