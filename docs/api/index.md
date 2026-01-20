# API Reference

ML Demo APIは、データセットと機械学習モデルを管理するためのREST APIです。

## Base URL

```
http://localhost:8000
```

## 認証

現在、APIは認証なしでアクセス可能です。本番環境では適切な認証を設定してください。

## エンドポイント一覧

| カテゴリ | エンドポイント | 説明 |
|----------|---------------|------|
| [Datasets](./datasets.md) | `/api/datasets` | データセット管理 |
| [Models](./models.md) | `/api/models` | 機械学習モデル管理 |
| Health | `/health` | ヘルスチェック |

## クイックスタート

### APIサーバー起動

```bash
cd backend
make api
# または
uv run uvicorn app.main:app --reload
```

### Swagger UI

APIドキュメントは自動生成されます:

- **Swagger UI**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **ReDoc**: [http://localhost:8000/redoc](http://localhost:8000/redoc)

## 共通レスポンス

### 成功レスポンス

```json
{
    "id": "uuid",
    "name": "resource_name",
    "created_at": "2024-01-20T12:00:00Z"
}
```

### エラーレスポンス

```json
{
    "detail": "Error message"
}
```

### HTTPステータスコード

| コード | 説明 |
|--------|------|
| 200 | 成功 |
| 201 | 作成成功 |
| 400 | リクエスト不正 |
| 404 | リソースが見つからない |
| 500 | サーバーエラー |
