from fastapi import APIRouter, HTTPException, Depends
from supabase import Client

from ..core.database import get_db
from ..schemas.model import ModelTrainRequest, ModelResponse, ModelDetail, TrainResult
from ..services.model_service import ModelService
from ..services.dataset_service import DatasetService

router = APIRouter(prefix="/api/model", tags=["model"])


def get_model_service(db: Client = Depends(get_db)) -> ModelService:
    return ModelService(db)


def get_dataset_service(db: Client = Depends(get_db)) -> DatasetService:
    return DatasetService(db)


@router.get("/list", response_model=list[ModelResponse])
async def list_models(service: ModelService = Depends(get_model_service)):
    """学習済みモデル一覧を取得"""
    return service.get_all()


@router.get("/{model_id}", response_model=ModelDetail)
async def get_model(
    model_id: str,
    service: ModelService = Depends(get_model_service),
):
    """特定のモデル詳細を取得"""
    model = service.get_by_id(model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    return model


@router.post("/train", response_model=TrainResult)
async def train_model(
    request: ModelTrainRequest,
    model_service: ModelService = Depends(get_model_service),
    dataset_service: DatasetService = Depends(get_dataset_service),
):
    """モデルを学習"""
    # データセットを取得
    dataset = dataset_service.get_by_id(request.dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    # 特徴量の検証
    available_features = dataset["feature_names"]
    invalid_features = [f for f in request.features if f not in available_features]
    if invalid_features:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid features: {invalid_features}. Available: {available_features}",
        )

    # モデル学習
    result = model_service.train(request, dataset)
    return result


@router.delete("/{model_id}")
async def delete_model(
    model_id: str,
    service: ModelService = Depends(get_model_service),
):
    """モデルを削除"""
    service.delete(model_id)
    return {"message": "Model deleted"}
