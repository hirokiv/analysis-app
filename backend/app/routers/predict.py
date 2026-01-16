from fastapi import APIRouter, HTTPException, Depends
from supabase import Client

from ..core.database import get_db
from ..schemas.prediction import PredictRequest, PredictResponse, PredictionHistory
from ..services.prediction_service import PredictionService
from ..services.model_service import ModelService

router = APIRouter(prefix="/api/predict", tags=["predict"])


def get_prediction_service(db: Client = Depends(get_db)) -> PredictionService:
    return PredictionService(db)


def get_model_service(db: Client = Depends(get_db)) -> ModelService:
    return ModelService(db)


@router.post("", response_model=PredictResponse)
async def predict(
    request: PredictRequest,
    prediction_service: PredictionService = Depends(get_prediction_service),
    model_service: ModelService = Depends(get_model_service),
):
    """予測を実行"""
    # モデルの存在確認
    model = model_service.get_by_id(request.model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")

    # 必要な特徴量の検証
    features_used = model["features_used"]
    missing_features = [f for f in features_used if f not in request.features]
    if missing_features:
        raise HTTPException(
            status_code=400,
            detail=f"Missing features: {missing_features}. Required: {features_used}",
        )

    try:
        result = prediction_service.predict(request)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/history", response_model=PredictionHistory)
async def get_prediction_history(
    model_id: str | None = None,
    limit: int = 100,
    service: PredictionService = Depends(get_prediction_service),
):
    """予測履歴を取得"""
    predictions = service.get_history(model_id=model_id, limit=limit)
    return PredictionHistory(predictions=predictions, total=len(predictions))


@router.delete("/{prediction_id}")
async def delete_prediction(
    prediction_id: str,
    service: PredictionService = Depends(get_prediction_service),
):
    """予測を削除"""
    service.delete(prediction_id)
    return {"message": "Prediction deleted"}
