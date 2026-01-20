"""
ModelRepository - 機械学習モデルの永続化を担当
"""
from dataclasses import dataclass, field
from typing import Optional, Literal, Any
from datetime import datetime
import io
import joblib

from .base import BaseRepository, NotFoundError, StorageError


TaskType = Literal['regression', 'classification']
ModelFormat = Literal['joblib', 'pickle', 'onnx']


@dataclass
class ModelMetadata:
    """モデルのメタデータ"""
    id: str
    name: str
    model_type: str
    task_type: TaskType
    created_at: datetime
    features: list[str] = field(default_factory=list)
    target_column: Optional[str] = None
    metrics: dict = field(default_factory=dict)
    hyperparameters: dict = field(default_factory=dict)
    dataset_id: Optional[str] = None
    created_by: Optional[str] = None

    @classmethod
    def from_dict(cls, data: dict) -> "ModelMetadata":
        """辞書からインスタンスを作成"""
        return cls(
            id=data["id"],
            name=data["name"],
            model_type=data["model_type"],
            task_type=data["task_type"],
            features=data.get("features") or [],
            target_column=data.get("target_column"),
            metrics=data.get("metrics") or {},
            hyperparameters=data.get("hyperparameters") or {},
            dataset_id=data.get("dataset_id"),
            created_at=datetime.fromisoformat(data["created_at"].replace("Z", "+00:00"))
                if isinstance(data.get("created_at"), str) else data.get("created_at"),
            created_by=data.get("created_by"),
        )


class ModelRepository(BaseRepository[Any]):
    """モデルリポジトリ"""

    @property
    def table_name(self) -> str:
        return "stored_models"

    @property
    def files_table_name(self) -> str:
        return "stored_model_files"

    @property
    def bucket_name(self) -> str:
        return "models"

    def save(
        self,
        model: Any,
        name: str,
        model_type: str,
        task_type: TaskType,
        features: list[str] = None,
        target_column: str = None,
        metrics: dict = None,
        hyperparameters: dict = None,
        dataset_id: str = None,
        created_by: str = None,
        format: ModelFormat = "joblib",
    ) -> str:
        """
        モデルを保存

        Args:
            model: 保存するモデルオブジェクト
            name: モデル名
            model_type: モデルの種類（linear_regression, logistic_regression, etc.）
            task_type: タスクの種類（regression, classification）
            features: 使用した特徴量リスト
            target_column: 目的変数名
            metrics: 評価指標
            hyperparameters: ハイパーパラメータ
            dataset_id: 学習に使用したデータセットID
            created_by: 作成者
            format: シリアライズ形式

        Returns:
            model_id: 作成されたモデルのID
        """
        # 1. メタデータ保存
        metadata = {
            "name": name,
            "model_type": model_type,
            "task_type": task_type,
            "features": features or [],
            "target_column": target_column,
            "metrics": metrics or {},
            "hyperparameters": hyperparameters or {},
            "dataset_id": dataset_id,
            "created_by": created_by,
        }
        result = self.client.table(self.table_name).insert(metadata).execute()
        model_id = result.data[0]["id"]

        try:
            # 2. モデルをシリアライズ
            buffer = io.BytesIO()
            if format == "joblib":
                joblib.dump(model, buffer)
                file_ext = "joblib"
            elif format == "pickle":
                import pickle
                pickle.dump(model, buffer)
                file_ext = "pkl"
            else:
                raise ValueError(f"Unsupported format: {format}")

            buffer.seek(0)
            file_bytes = buffer.getvalue()

            # 3. Storageに保存
            storage_path = f"{model_id}/model.{file_ext}"
            self.client.storage.from_(self.bucket_name).upload(
                storage_path,
                file_bytes,
                file_options={"content-type": "application/octet-stream"}
            )

            # 4. ファイル参照を保存
            self.client.table(self.files_table_name).insert({
                "model_id": model_id,
                "storage_path": storage_path,
                "format": format,
                "size_bytes": len(file_bytes)
            }).execute()

            return model_id

        except Exception as e:
            # ロールバック: メタデータを削除
            self.client.table(self.table_name).delete().eq("id", model_id).execute()
            raise StorageError(f"Failed to save model file: {e}")

    def load(self, model_id: str) -> Any:
        """
        モデルを読み込み

        Args:
            model_id: モデルID

        Returns:
            モデルオブジェクト
        """
        # 1. ファイルパス取得
        result = self.client.table(self.files_table_name)\
            .select("storage_path, format")\
            .eq("model_id", model_id)\
            .single().execute()

        if not result.data:
            raise NotFoundError(f"Model not found: {model_id}")

        storage_path = result.data["storage_path"]
        format = result.data["format"]

        try:
            # 2. Storageから読み込み
            data = self.client.storage.from_(self.bucket_name).download(storage_path)

            # 3. デシリアライズ
            if format == "joblib":
                return joblib.load(io.BytesIO(data))
            elif format == "pickle":
                import pickle
                return pickle.load(io.BytesIO(data))
            else:
                raise ValueError(f"Unsupported format: {format}")

        except Exception as e:
            raise StorageError(f"Failed to load model file: {e}")

    def get_metadata(self, model_id: str) -> ModelMetadata:
        """メタデータのみ取得"""
        result = self.client.table(self.table_name)\
            .select("*")\
            .eq("id", model_id)\
            .single().execute()

        if not result.data:
            raise NotFoundError(f"Model not found: {model_id}")

        return ModelMetadata.from_dict(result.data)

    def list_all(
        self,
        model_type: str = None,
        task_type: TaskType = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[ModelMetadata]:
        """
        一覧取得

        Args:
            model_type: モデル種類でフィルタ
            task_type: タスク種類でフィルタ
            limit: 取得件数
            offset: オフセット

        Returns:
            ModelMetadataのリスト
        """
        query = self.client.table(self.table_name).select("*")

        if model_type:
            query = query.eq("model_type", model_type)
        if task_type:
            query = query.eq("task_type", task_type)

        result = query.order("created_at", desc=True)\
            .range(offset, offset + limit - 1).execute()

        return [ModelMetadata.from_dict(row) for row in result.data]

    def count(self, model_type: str = None, task_type: TaskType = None) -> int:
        """件数取得"""
        query = self.client.table(self.table_name)\
            .select("id", count="exact")

        if model_type:
            query = query.eq("model_type", model_type)
        if task_type:
            query = query.eq("task_type", task_type)

        result = query.execute()
        return result.count or 0

    def delete(self, model_id: str) -> bool:
        """
        削除（Storageファイルも削除）

        Args:
            model_id: モデルID

        Returns:
            成功したかどうか
        """
        try:
            # 1. ファイルパス取得
            file_result = self.client.table(self.files_table_name)\
                .select("storage_path")\
                .eq("model_id", model_id)\
                .execute()

            # 2. Storageから削除
            if file_result.data:
                paths = [f["storage_path"] for f in file_result.data]
                self.client.storage.from_(self.bucket_name).remove(paths)

            # 3. DB削除（CASCADE で model_files も削除）
            self.client.table(self.table_name)\
                .delete().eq("id", model_id).execute()

            return True
        except Exception:
            return False

    def update_metadata(
        self,
        model_id: str,
        name: str = None,
        metrics: dict = None,
    ) -> ModelMetadata:
        """メタデータを更新"""
        updates = {}
        if name is not None:
            updates["name"] = name
        if metrics is not None:
            updates["metrics"] = metrics

        if not updates:
            return self.get_metadata(model_id)

        result = self.client.table(self.table_name)\
            .update(updates)\
            .eq("id", model_id)\
            .execute()

        if not result.data:
            raise NotFoundError(f"Model not found: {model_id}")

        return ModelMetadata.from_dict(result.data[0])

    def find_by_dataset(self, dataset_id: str) -> list[ModelMetadata]:
        """特定のデータセットで学習されたモデルを検索"""
        result = self.client.table(self.table_name)\
            .select("*")\
            .eq("dataset_id", dataset_id)\
            .order("created_at", desc=True)\
            .execute()

        return [ModelMetadata.from_dict(row) for row in result.data]
