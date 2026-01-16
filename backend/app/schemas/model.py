from pydantic import BaseModel
from datetime import datetime


class ModelTrainRequest(BaseModel):
    dataset_id: str
    name: str | None = None
    features: list[str]
    test_size: float = 0.2


class ModelResponse(BaseModel):
    id: str
    dataset_id: str
    name: str
    model_type: str
    r2_score: float | None
    mse: float | None
    mae: float | None
    features_used: list[str]
    test_size: float
    created_at: datetime

    class Config:
        from_attributes = True


class ModelDetail(ModelResponse):
    coefficients: dict[str, float] | None
    intercept: float | None


class TrainResult(BaseModel):
    model_id: str
    r2_score: float
    mse: float
    mae: float
    coefficients: dict[str, float]
    intercept: float
    train_size: int
    test_size: int
