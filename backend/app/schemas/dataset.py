from pydantic import BaseModel
from datetime import datetime
from typing import Any


class DatasetBase(BaseModel):
    name: str
    description: str | None = None
    feature_names: list[str]
    target_name: str = "target"


class DatasetCreate(DatasetBase):
    data: list[dict[str, Any]]


class DatasetResponse(DatasetBase):
    id: str
    row_count: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DatasetDetail(DatasetResponse):
    data: list[dict[str, Any]]


class DatasetStats(BaseModel):
    feature: str
    min: float
    max: float
    mean: float
    std: float
    correlation_with_target: float
