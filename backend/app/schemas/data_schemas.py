"""
Data API Schemas - データセット・モデル管理API用
"""
from pydantic import BaseModel, Field
from typing import Optional, Literal
from datetime import datetime


# ============================================
# Dataset Schemas
# ============================================

class DatasetBase(BaseModel):
    """データセット基本情報"""
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    source_module: Literal['cleansing', 'model_learning', 'ratebook', 'upload'] = 'upload'


class DatasetCreate(DatasetBase):
    """データセット作成リクエスト（ファイルアップロード時のメタデータ）"""
    pass


class DatasetMetadataResponse(DatasetBase):
    """データセットメタデータレスポンス"""
    id: str
    row_count: int
    column_names: list[str]
    created_at: datetime
    created_by: Optional[str] = None

    class Config:
        from_attributes = True


class DatasetListResponse(BaseModel):
    """データセット一覧レスポンス"""
    items: list[DatasetMetadataResponse]
    total: int
    limit: int
    offset: int


class DatasetUpdateRequest(BaseModel):
    """データセット更新リクエスト"""
    name: Optional[str] = None
    description: Optional[str] = None


# ============================================
# Model Schemas
# ============================================

class ModelBase(BaseModel):
    """モデル基本情報"""
    name: str = Field(..., min_length=1, max_length=255)
    model_type: str
    task_type: Literal['regression', 'classification']


class ModelCreate(ModelBase):
    """モデル作成リクエスト（ファイルアップロード時のメタデータ）"""
    features: list[str] = []
    target_column: Optional[str] = None
    metrics: dict = {}
    hyperparameters: dict = {}
    dataset_id: Optional[str] = None


class ModelMetadataResponse(ModelBase):
    """モデルメタデータレスポンス"""
    id: str
    features: list[str]
    target_column: Optional[str]
    metrics: dict
    hyperparameters: dict
    dataset_id: Optional[str]
    created_at: datetime
    created_by: Optional[str] = None

    class Config:
        from_attributes = True


class ModelListResponse(BaseModel):
    """モデル一覧レスポンス"""
    items: list[ModelMetadataResponse]
    total: int
    limit: int
    offset: int


class ModelUpdateRequest(BaseModel):
    """モデル更新リクエスト"""
    name: Optional[str] = None
    metrics: Optional[dict] = None


# ============================================
# Common Schemas
# ============================================

class MessageResponse(BaseModel):
    """汎用メッセージレスポンス"""
    message: str


class ErrorResponse(BaseModel):
    """エラーレスポンス"""
    detail: str
