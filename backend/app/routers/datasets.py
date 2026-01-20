"""
Datasets API Router - データセット管理
"""
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form, Query
from fastapi.responses import StreamingResponse
from supabase import Client
from typing import Optional
import pandas as pd
import io

from ..core.database import get_db
from ..schemas.data_schemas import (
    DatasetMetadataResponse,
    DatasetListResponse,
    DatasetUpdateRequest,
    MessageResponse,
)

# Repository import（lib.repositoriesから）
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../'))
from lib.repositories import DatasetRepository, DatasetMetadata, NotFoundError, StorageError

router = APIRouter(prefix="/api/datasets", tags=["datasets"])


def get_dataset_repository(db: Client = Depends(get_db)) -> DatasetRepository:
    """DatasetRepositoryのDI"""
    return DatasetRepository(db)


def metadata_to_response(metadata: DatasetMetadata) -> DatasetMetadataResponse:
    """DatasetMetadata -> DatasetMetadataResponse 変換"""
    return DatasetMetadataResponse(
        id=metadata.id,
        name=metadata.name,
        description=metadata.description,
        source_module=metadata.source_module,
        row_count=metadata.row_count,
        column_names=metadata.column_names,
        created_at=metadata.created_at,
        created_by=metadata.created_by,
    )


@router.get("", response_model=DatasetListResponse)
async def list_datasets(
    source_module: Optional[str] = Query(None, description="フィルタ: 作成元モジュール"),
    limit: int = Query(50, ge=1, le=100, description="取得件数"),
    offset: int = Query(0, ge=0, description="オフセット"),
    repo: DatasetRepository = Depends(get_dataset_repository),
):
    """
    データセット一覧を取得

    - **source_module**: cleansing, model_learning, ratebook, upload でフィルタ
    - **limit**: 取得件数（最大100）
    - **offset**: ページネーション用オフセット
    """
    items = repo.list_all(source_module=source_module, limit=limit, offset=offset)
    total = repo.count(source_module=source_module)

    return DatasetListResponse(
        items=[metadata_to_response(m) for m in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{dataset_id}", response_model=DatasetMetadataResponse)
async def get_dataset_metadata(
    dataset_id: str,
    repo: DatasetRepository = Depends(get_dataset_repository),
):
    """
    データセットのメタデータを取得
    """
    try:
        metadata = repo.get_metadata(dataset_id)
        return metadata_to_response(metadata)
    except NotFoundError:
        raise HTTPException(status_code=404, detail=f"Dataset not found: {dataset_id}")


@router.get("/{dataset_id}/download")
async def download_dataset(
    dataset_id: str,
    format: str = Query("parquet", description="出力形式: parquet または csv"),
    repo: DatasetRepository = Depends(get_dataset_repository),
):
    """
    データセットをダウンロード

    - **format**: parquet（デフォルト）または csv
    """
    try:
        df = repo.load(dataset_id)
        metadata = repo.get_metadata(dataset_id)

        buffer = io.BytesIO()
        if format == "csv":
            df.to_csv(buffer, index=False)
            buffer.seek(0)
            media_type = "text/csv"
            filename = f"{metadata.name}.csv"
        else:
            df.to_parquet(buffer, index=False)
            buffer.seek(0)
            media_type = "application/octet-stream"
            filename = f"{metadata.name}.parquet"

        return StreamingResponse(
            buffer,
            media_type=media_type,
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    except NotFoundError:
        raise HTTPException(status_code=404, detail=f"Dataset not found: {dataset_id}")
    except StorageError as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("", response_model=DatasetMetadataResponse)
async def upload_dataset(
    file: UploadFile = File(..., description="CSV または Parquet ファイル"),
    name: str = Form(..., description="データセット名"),
    description: Optional[str] = Form(None, description="説明"),
    source_module: str = Form("upload", description="作成元モジュール"),
    repo: DatasetRepository = Depends(get_dataset_repository),
):
    """
    データセットをアップロード

    - **file**: CSV または Parquet ファイル
    - **name**: データセット名
    - **source_module**: cleansing, model_learning, ratebook, upload
    """
    # ファイル形式の判定
    filename = file.filename or ""
    if filename.endswith(".csv"):
        df = pd.read_csv(file.file)
    elif filename.endswith(".parquet"):
        df = pd.read_parquet(file.file)
    else:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file format. Use CSV or Parquet."
        )

    try:
        dataset_id = repo.save(
            df=df,
            name=name,
            source_module=source_module,
            description=description,
        )
        metadata = repo.get_metadata(dataset_id)
        return metadata_to_response(metadata)
    except StorageError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save dataset: {e}")


@router.patch("/{dataset_id}", response_model=DatasetMetadataResponse)
async def update_dataset(
    dataset_id: str,
    update: DatasetUpdateRequest,
    repo: DatasetRepository = Depends(get_dataset_repository),
):
    """
    データセットのメタデータを更新
    """
    try:
        metadata = repo.update_metadata(
            dataset_id=dataset_id,
            name=update.name,
            description=update.description,
        )
        return metadata_to_response(metadata)
    except NotFoundError:
        raise HTTPException(status_code=404, detail=f"Dataset not found: {dataset_id}")


@router.delete("/{dataset_id}", response_model=MessageResponse)
async def delete_dataset(
    dataset_id: str,
    repo: DatasetRepository = Depends(get_dataset_repository),
):
    """
    データセットを削除（Storageのファイルも削除）
    """
    success = repo.delete(dataset_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Dataset not found: {dataset_id}")

    return MessageResponse(message=f"Dataset {dataset_id} deleted")
