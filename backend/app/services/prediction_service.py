import json
import numpy as np
from supabase import Client

from ..schemas.prediction import PredictRequest, PredictResponse
from .model_service import ModelService


class PredictionService:
    def __init__(self, db: Client):
        self.db = db
        self.model_service = ModelService(db)

    def predict(self, request: PredictRequest) -> PredictResponse:
        # モデル情報を取得
        model_data = self.model_service.get_by_id(request.model_id)
        if not model_data:
            raise ValueError(f"Model not found: {request.model_id}")

        # 係数と切片を取得
        coefficients = model_data.get("coefficients")
        if isinstance(coefficients, str):
            coefficients = json.loads(coefficients)
        intercept = model_data.get("intercept", 0)

        if not coefficients:
            raise ValueError(f"Model has no coefficients: {request.model_id}")

        # 特徴量を正しい順序で配列に
        features_used = model_data["features_used"]

        # 線形回帰の予測: y = intercept + sum(coef * x)
        predicted_value = intercept
        for feature in features_used:
            predicted_value += coefficients[feature] * request.features[feature]
        predicted_value = float(predicted_value)

        # 予測結果を保存
        prediction_data = {
            "model_id": request.model_id,
            "input_features": json.dumps(request.features),
            "predicted_value": predicted_value,
        }

        response = self.db.table("predictions").insert(prediction_data).execute()
        saved = response.data[0]

        return PredictResponse(
            id=saved["id"],
            model_id=saved["model_id"],
            input_features=request.features,
            predicted_value=predicted_value,
            created_at=saved["created_at"],
        )

    def get_history(self, model_id: str | None = None, limit: int = 100) -> list[dict]:
        query = self.db.table("predictions").select("*")

        if model_id:
            query = query.eq("model_id", model_id)

        response = query.order("created_at", desc=True).limit(limit).execute()

        # input_featuresをパース
        results = []
        for item in response.data:
            if isinstance(item["input_features"], str):
                item["input_features"] = json.loads(item["input_features"])
            results.append(item)

        return results

    def delete(self, prediction_id: str) -> bool:
        self.db.table("predictions").delete().eq("id", prediction_id).execute()
        return True
