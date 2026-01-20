"""
ML Models API Router - 機械学習モデル管理
"""
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form, Query
from fastapi.responses import StreamingResponse
from supabase import Client
from typing import Optional
import io
import json
import joblib

from ..core.database import get_db
from ..schemas.data_schemas import (
    ModelMetadataResponse,
    ModelListResponse,
    ModelUpdateRequest,
    MessageResponse,
)

# Repository import（lib.repositoriesから）
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../'))
from lib.repositories import ModelRepository, ModelMetadata, NotFoundError, StorageError

router = APIRouter(prefix="/api/models", tags=["models"])


def get_model_repository(db: Client = Depends(get_db)) -> ModelRepository:
    """ModelRepositoryのDI"""
    return ModelRepository(db)


def metadata_to_response(metadata: ModelMetadata) -> ModelMetadataResponse:
    """ModelMetadata -> ModelMetadataResponse 変換"""
    return ModelMetadataResponse(
        id=metadata.id,
        name=metadata.name,
        model_type=metadata.model_type,
        task_type=metadata.task_type,
        features=metadata.features,
        target_column=metadata.target_column,
        metrics=metadata.metrics,
        hyperparameters=metadata.hyperparameters,
        dataset_id=metadata.dataset_id,
        created_at=metadata.created_at,
        created_by=metadata.created_by,
    )


@router.get("", response_model=ModelListResponse)
async def list_models(
    model_type: Optional[str] = Query(None, description="フィルタ: モデル種類"),
    task_type: Optional[str] = Query(None, description="フィルタ: タスク種類"),
    limit: int = Query(50, ge=1, le=100, description="取得件数"),
    offset: int = Query(0, ge=0, description="オフセット"),
    repo: ModelRepository = Depends(get_model_repository),
):
    """
    モデル一覧を取得

    - **model_type**: linear_regression, logistic_regression など
    - **task_type**: regression または classification
    """
    items = repo.list_all(model_type=model_type, task_type=task_type, limit=limit, offset=offset)
    total = repo.count(model_type=model_type, task_type=task_type)

    return ModelListResponse(
        items=[metadata_to_response(m) for m in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{model_id}", response_model=ModelMetadataResponse)
async def get_model_metadata(
    model_id: str,
    repo: ModelRepository = Depends(get_model_repository),
):
    """
    モデルのメタデータを取得
    """
    try:
        metadata = repo.get_metadata(model_id)
        return metadata_to_response(metadata)
    except NotFoundError:
        raise HTTPException(status_code=404, detail=f"Model not found: {model_id}")


@router.get("/{model_id}/download")
async def download_model(
    model_id: str,
    repo: ModelRepository = Depends(get_model_repository),
):
    """
    モデルファイルをダウンロード（joblib形式）
    """
    try:
        model = repo.load(model_id)
        metadata = repo.get_metadata(model_id)

        buffer = io.BytesIO()
        joblib.dump(model, buffer)
        buffer.seek(0)

        return StreamingResponse(
            buffer,
            media_type="application/octet-stream",
            headers={
                "Content-Disposition": f"attachment; filename={metadata.name}.joblib"
            }
        )
    except NotFoundError:
        raise HTTPException(status_code=404, detail=f"Model not found: {model_id}")
    except StorageError as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("", response_model=ModelMetadataResponse)
async def upload_model(
    file: UploadFile = File(..., description="Joblib または Pickle ファイル"),
    name: str = Form(..., description="モデル名"),
    model_type: str = Form(..., description="モデル種類"),
    task_type: str = Form(..., description="タスク種類: regression または classification"),
    features: str = Form("[]", description="特徴量リスト（JSON形式）"),
    target_column: Optional[str] = Form(None, description="目的変数名"),
    metrics: str = Form("{}", description="評価指標（JSON形式）"),
    hyperparameters: str = Form("{}", description="ハイパーパラメータ（JSON形式）"),
    dataset_id: Optional[str] = Form(None, description="学習に使用したデータセットID"),
    repo: ModelRepository = Depends(get_model_repository),
):
    """
    モデルをアップロード

    - **file**: Joblib または Pickle ファイル
    - **name**: モデル名
    - **model_type**: linear_regression, logistic_regression, lightgbm_regressor など
    - **task_type**: regression または classification
    - **features**: 特徴量リスト（JSON形式: ["feature1", "feature2"]）
    - **metrics**: 評価指標（JSON形式: {"r2": 0.95}）
    """
    # JSONパース
    try:
        features_list = json.loads(features)
        metrics_dict = json.loads(metrics)
        hyperparameters_dict = json.loads(hyperparameters)
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=400, detail=f"Invalid JSON format: {e}")

    # task_type validation
    if task_type not in ['regression', 'classification']:
        raise HTTPException(
            status_code=400,
            detail="task_type must be 'regression' or 'classification'"
        )

    # モデルファイルの読み込み
    filename = file.filename or ""
    try:
        file_content = file.file.read()
        model = joblib.load(io.BytesIO(file_content))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to load model file: {e}")

    try:
        model_id = repo.save(
            model=model,
            name=name,
            model_type=model_type,
            task_type=task_type,
            features=features_list,
            target_column=target_column,
            metrics=metrics_dict,
            hyperparameters=hyperparameters_dict,
            dataset_id=dataset_id,
        )
        metadata = repo.get_metadata(model_id)
        return metadata_to_response(metadata)
    except StorageError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save model: {e}")


@router.patch("/{model_id}", response_model=ModelMetadataResponse)
async def update_model(
    model_id: str,
    update: ModelUpdateRequest,
    repo: ModelRepository = Depends(get_model_repository),
):
    """
    モデルのメタデータを更新
    """
    try:
        metadata = repo.update_metadata(
            model_id=model_id,
            name=update.name,
            metrics=update.metrics,
        )
        return metadata_to_response(metadata)
    except NotFoundError:
        raise HTTPException(status_code=404, detail=f"Model not found: {model_id}")


@router.delete("/{model_id}", response_model=MessageResponse)
async def delete_model(
    model_id: str,
    repo: ModelRepository = Depends(get_model_repository),
):
    """
    モデルを削除（Storageのファイルも削除）
    """
    success = repo.delete(model_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Model not found: {model_id}")

    return MessageResponse(message=f"Model {model_id} deleted")


@router.get("/by-dataset/{dataset_id}", response_model=list[ModelMetadataResponse])
async def get_models_by_dataset(
    dataset_id: str,
    repo: ModelRepository = Depends(get_model_repository),
):
    """
    特定のデータセットで学習されたモデル一覧を取得
    """
    models = repo.find_by_dataset(dataset_id)
    return [metadata_to_response(m) for m in models]
