from fastapi import APIRouter, HTTPException, Depends
from supabase import Client

from ..core.database import get_db
from ..schemas.dataset import DatasetCreate, DatasetResponse, DatasetDetail, DatasetStats
from ..services.dataset_service import DatasetService

router = APIRouter(prefix="/api/data", tags=["data"])


def get_dataset_service(db: Client = Depends(get_db)) -> DatasetService:
    return DatasetService(db)


@router.get("/datasets", response_model=list[DatasetResponse])
async def list_datasets(service: DatasetService = Depends(get_dataset_service)):
    """データセット一覧を取得"""
    return service.get_all()


@router.get("/datasets/{dataset_id}", response_model=DatasetDetail)
async def get_dataset(
    dataset_id: str,
    service: DatasetService = Depends(get_dataset_service),
):
    """特定のデータセットを取得"""
    dataset = service.get_by_id(dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    return dataset


@router.post("/datasets", response_model=DatasetResponse)
async def create_dataset(
    dataset: DatasetCreate,
    service: DatasetService = Depends(get_dataset_service),
):
    """新しいデータセットを作成"""
    return service.create(dataset)


@router.delete("/datasets/{dataset_id}")
async def delete_dataset(
    dataset_id: str,
    service: DatasetService = Depends(get_dataset_service),
):
    """データセットを削除"""
    service.delete(dataset_id)
    return {"message": "Dataset deleted"}


@router.get("/datasets/{dataset_id}/stats", response_model=list[DatasetStats])
async def get_dataset_stats(
    dataset_id: str,
    service: DatasetService = Depends(get_dataset_service),
):
    """データセットの統計情報を取得"""
    stats = service.get_statistics(dataset_id)
    if not stats:
        raise HTTPException(status_code=404, detail="Dataset not found")
    return stats


@router.post("/load-sample", response_model=DatasetResponse)
async def load_sample_dataset(service: DatasetService = Depends(get_dataset_service)):
    """サンプルデータセット（California Housing）を読み込み"""
    return service.load_boston_dataset()
