# Datasets API

データセットの管理（アップロード、ダウンロード、一覧取得、削除）を行うAPIです。

## エンドポイント

| メソッド | パス | 説明 |
|----------|------|------|
| GET | `/api/datasets` | データセット一覧取得 |
| POST | `/api/datasets` | データセットアップロード |
| GET | `/api/datasets/{id}` | メタデータ取得 |
| GET | `/api/datasets/{id}/download` | データダウンロード |
| PATCH | `/api/datasets/{id}` | メタデータ更新 |
| DELETE | `/api/datasets/{id}` | データセット削除 |

---

## GET /api/datasets

データセット一覧を取得します。

### Query Parameters

| パラメータ | 型 | 必須 | 説明 |
|------------|-----|------|------|
| source_module | string | No | フィルタ: `cleansing`, `model_learning`, `ratebook`, `upload` |
| limit | integer | No | 取得件数（デフォルト: 50, 最大: 100） |
| offset | integer | No | オフセット（デフォルト: 0） |

### Response

```json
{
    "items": [
        {
            "id": "8f226a7d-4617-4a55-8887-7ad905f56743",
            "name": "sales_data_2024",
            "description": "2024年の売上データ",
            "source_module": "upload",
            "row_count": 10000,
            "column_names": ["date", "product", "sales", "region"],
            "created_at": "2024-01-20T12:00:00Z",
            "created_by": null
        }
    ],
    "total": 100,
    "limit": 50,
    "offset": 0
}
```

### Example

```bash
# 全データセット取得
curl http://localhost:8000/api/datasets

# クレンジング結果のみ取得
curl "http://localhost:8000/api/datasets?source_module=cleansing"

# ページネーション
curl "http://localhost:8000/api/datasets?limit=10&offset=20"
```

---

## POST /api/datasets

データセットをアップロードします。

### Request

**Content-Type**: `multipart/form-data`

| フィールド | 型 | 必須 | 説明 |
|------------|-----|------|------|
| file | file | Yes | CSVまたはParquetファイル |
| name | string | Yes | データセット名 |
| description | string | No | 説明 |
| source_module | string | No | 作成元モジュール（デフォルト: `upload`） |

### Response

```json
{
    "id": "8f226a7d-4617-4a55-8887-7ad905f56743",
    "name": "sales_data_2024",
    "description": "2024年の売上データ",
    "source_module": "upload",
    "row_count": 10000,
    "column_names": ["date", "product", "sales", "region"],
    "created_at": "2024-01-20T12:00:00Z",
    "created_by": null
}
```

### Example

```bash
# CSVファイルをアップロード
curl -X POST http://localhost:8000/api/datasets \
  -F "file=@data.csv" \
  -F "name=sales_data_2024" \
  -F "description=2024年の売上データ"

# Parquetファイルをアップロード
curl -X POST http://localhost:8000/api/datasets \
  -F "file=@data.parquet" \
  -F "name=processed_data" \
  -F "source_module=cleansing"
```

---

## GET /api/datasets/{id}

データセットのメタデータを取得します。

### Path Parameters

| パラメータ | 型 | 説明 |
|------------|-----|------|
| id | uuid | データセットID |

### Response

```json
{
    "id": "8f226a7d-4617-4a55-8887-7ad905f56743",
    "name": "sales_data_2024",
    "description": "2024年の売上データ",
    "source_module": "upload",
    "row_count": 10000,
    "column_names": ["date", "product", "sales", "region"],
    "created_at": "2024-01-20T12:00:00Z",
    "created_by": null
}
```

### Example

```bash
curl http://localhost:8000/api/datasets/8f226a7d-4617-4a55-8887-7ad905f56743
```

---

## GET /api/datasets/{id}/download

データセットをダウンロードします。

### Path Parameters

| パラメータ | 型 | 説明 |
|------------|-----|------|
| id | uuid | データセットID |

### Query Parameters

| パラメータ | 型 | 必須 | 説明 |
|------------|-----|------|------|
| format | string | No | 出力形式: `parquet`（デフォルト）または `csv` |

### Response

バイナリファイルが返されます。

- **Content-Type**: `application/octet-stream`（Parquet）または `text/csv`（CSV）
- **Content-Disposition**: `attachment; filename={name}.{format}`

### Example

```bash
# Parquet形式でダウンロード
curl -o data.parquet \
  http://localhost:8000/api/datasets/8f226a7d-4617-4a55-8887-7ad905f56743/download

# CSV形式でダウンロード
curl -o data.csv \
  "http://localhost:8000/api/datasets/8f226a7d-4617-4a55-8887-7ad905f56743/download?format=csv"
```

---

## PATCH /api/datasets/{id}

データセットのメタデータを更新します。

### Path Parameters

| パラメータ | 型 | 説明 |
|------------|-----|------|
| id | uuid | データセットID |

### Request Body

```json
{
    "name": "new_name",
    "description": "Updated description"
}
```

### Response

更新後のメタデータが返されます。

### Example

```bash
curl -X PATCH http://localhost:8000/api/datasets/8f226a7d-4617-4a55-8887-7ad905f56743 \
  -H "Content-Type: application/json" \
  -d '{"name": "sales_data_2024_v2", "description": "Updated dataset"}'
```

---

## DELETE /api/datasets/{id}

データセットを削除します（Storageのファイルも削除されます）。

### Path Parameters

| パラメータ | 型 | 説明 |
|------------|-----|------|
| id | uuid | データセットID |

### Response

```json
{
    "message": "Dataset 8f226a7d-4617-4a55-8887-7ad905f56743 deleted"
}
```

### Example

```bash
curl -X DELETE http://localhost:8000/api/datasets/8f226a7d-4617-4a55-8887-7ad905f56743
```

---

## Python クライアント例

```python
import requests
import pandas as pd
import io

BASE_URL = "http://localhost:8000"

# アップロード
def upload_dataset(df: pd.DataFrame, name: str) -> dict:
    buffer = io.BytesIO()
    df.to_parquet(buffer, index=False)
    buffer.seek(0)

    response = requests.post(
        f"{BASE_URL}/api/datasets",
        files={"file": (f"{name}.parquet", buffer, "application/octet-stream")},
        data={"name": name, "source_module": "upload"}
    )
    return response.json()

# ダウンロード
def download_dataset(dataset_id: str) -> pd.DataFrame:
    response = requests.get(f"{BASE_URL}/api/datasets/{dataset_id}/download")
    return pd.read_parquet(io.BytesIO(response.content))

# 一覧取得
def list_datasets() -> list:
    response = requests.get(f"{BASE_URL}/api/datasets")
    return response.json()["items"]
```
