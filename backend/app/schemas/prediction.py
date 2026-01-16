from pydantic import BaseModel
from datetime import datetime


class PredictRequest(BaseModel):
    model_id: str
    features: dict[str, float]


class PredictResponse(BaseModel):
    id: str
    model_id: str
    input_features: dict[str, float]
    predicted_value: float
    created_at: datetime

    class Config:
        from_attributes = True


class PredictionHistory(BaseModel):
    predictions: list[PredictResponse]
    total: int
