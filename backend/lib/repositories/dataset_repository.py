"""
DatasetRepository - データセットの永続化を担当
"""
from dataclasses import dataclass
from typing import Optional, Literal
from datetime import datetime
import pandas as pd
import io

from .base import BaseRepository, NotFoundError, StorageError


SourceModule = Literal['cleansing', 'model_learning', 'ratebook', 'upload']
FileType = Literal['parquet', 'csv']


@dataclass
class DatasetMetadata:
    """データセットのメタデータ"""
    id: str
    name: str
    source_module: SourceModule
    row_count: int
    column_names: list[str]
    created_at: datetime
    description: Optional[str] = None
    created_by: Optional[str] = None

    @classmethod
    def from_dict(cls, data: dict) -> "DatasetMetadata":
        """辞書からインスタンスを作成"""
        return cls(
            id=data["id"],
            name=data["name"],
            description=data.get("description"),
            source_module=data["source_module"],
            row_count=data.get("row_count", 0),
            column_names=data.get("column_names", []),
            created_at=datetime.fromisoformat(data["created_at"].replace("Z", "+00:00"))
                if isinstance(data.get("created_at"), str) else data.get("created_at"),
            created_by=data.get("created_by"),
        )


class DatasetRepository(BaseRepository[pd.DataFrame]):
    """データセットリポジトリ"""

    @property
    def table_name(self) -> str:
        return "stored_datasets"

    @property
    def files_table_name(self) -> str:
        return "stored_dataset_files"

    @property
    def bucket_name(self) -> str:
        return "datasets"

    def save(
        self,
        df: pd.DataFrame,
        name: str,
        source_module: SourceModule,
        description: str = None,
        created_by: str = None,
        file_type: FileType = "parquet",
    ) -> str:
        """
        DataFrameを保存

        Args:
            df: 保存するDataFrame
            name: データセット名
            source_module: 作成元モジュール
            description: 説明（任意）
            created_by: 作成者（任意）
            file_type: ファイル形式（parquet推奨）

        Returns:
            dataset_id: 作成されたデータセットのID
        """
        # 1. メタデータ保存
        metadata = {
            "name": name,
            "description": description,
            "source_module": source_module,
            "row_count": len(df),
            "column_names": df.columns.tolist(),
            "created_by": created_by,
        }
        result = self.client.table(self.table_name).insert(metadata).execute()
        dataset_id = result.data[0]["id"]

        try:
            # 2. ファイルをStorageに保存
            buffer = io.BytesIO()
            if file_type == "parquet":
                df.to_parquet(buffer, index=False, compression='snappy')
                content_type = "application/octet-stream"
                file_ext = "parquet"
            else:
                df.to_csv(buffer, index=False)
                content_type = "text/csv"
                file_ext = "csv"

            buffer.seek(0)
            file_bytes = buffer.getvalue()

            storage_path = f"{dataset_id}/data.{file_ext}"
            self.client.storage.from_(self.bucket_name).upload(
                storage_path,
                file_bytes,
                file_options={"content-type": content_type}
            )

            # 3. ファイル参照を保存
            self.client.table(self.files_table_name).insert({
                "dataset_id": dataset_id,
                "storage_path": storage_path,
                "file_type": file_type,
                "size_bytes": len(file_bytes)
            }).execute()

            return dataset_id

        except Exception as e:
            # ロールバック: メタデータを削除
            self.client.table(self.table_name).delete().eq("id", dataset_id).execute()
            raise StorageError(f"Failed to save dataset file: {e}")

    def load(self, dataset_id: str) -> pd.DataFrame:
        """
        DataFrameを読み込み

        Args:
            dataset_id: データセットID

        Returns:
            DataFrame
        """
        # 1. ファイルパス取得
        result = self.client.table(self.files_table_name)\
            .select("storage_path, file_type")\
            .eq("dataset_id", dataset_id)\
            .single().execute()

        if not result.data:
            raise NotFoundError(f"Dataset not found: {dataset_id}")

        storage_path = result.data["storage_path"]
        file_type = result.data["file_type"]

        try:
            # 2. Storageから読み込み
            data = self.client.storage.from_(self.bucket_name).download(storage_path)

            # 3. DataFrameに変換
            if file_type == "parquet":
                return pd.read_parquet(io.BytesIO(data))
            else:
                return pd.read_csv(io.BytesIO(data))

        except Exception as e:
            raise StorageError(f"Failed to load dataset file: {e}")

    def get_metadata(self, dataset_id: str) -> DatasetMetadata:
        """メタデータのみ取得"""
        result = self.client.table(self.table_name)\
            .select("*")\
            .eq("id", dataset_id)\
            .single().execute()

        if not result.data:
            raise NotFoundError(f"Dataset not found: {dataset_id}")

        return DatasetMetadata.from_dict(result.data)

    def list_all(
        self,
        source_module: SourceModule = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[DatasetMetadata]:
        """
        一覧取得

        Args:
            source_module: フィルタ条件（任意）
            limit: 取得件数
            offset: オフセット

        Returns:
            DatasetMetadataのリスト
        """
        query = self.client.table(self.table_name).select("*")

        if source_module:
            query = query.eq("source_module", source_module)

        result = query.order("created_at", desc=True)\
            .range(offset, offset + limit - 1).execute()

        return [DatasetMetadata.from_dict(row) for row in result.data]

    def count(self, source_module: SourceModule = None) -> int:
        """件数取得"""
        query = self.client.table(self.table_name)\
            .select("id", count="exact")

        if source_module:
            query = query.eq("source_module", source_module)

        result = query.execute()
        return result.count or 0

    def delete(self, dataset_id: str) -> bool:
        """
        削除（Storageファイルも削除）

        Args:
            dataset_id: データセットID

        Returns:
            成功したかどうか
        """
        try:
            # 1. ファイルパス取得
            file_result = self.client.table(self.files_table_name)\
                .select("storage_path")\
                .eq("dataset_id", dataset_id)\
                .execute()

            # 2. Storageから削除
            if file_result.data:
                paths = [f["storage_path"] for f in file_result.data]
                self.client.storage.from_(self.bucket_name).remove(paths)

            # 3. DB削除（CASCADE で dataset_files も削除）
            self.client.table(self.table_name)\
                .delete().eq("id", dataset_id).execute()

            return True
        except Exception:
            return False

    def update_metadata(
        self,
        dataset_id: str,
        name: str = None,
        description: str = None,
    ) -> DatasetMetadata:
        """メタデータを更新"""
        updates = {}
        if name is not None:
            updates["name"] = name
        if description is not None:
            updates["description"] = description

        if not updates:
            return self.get_metadata(dataset_id)

        result = self.client.table(self.table_name)\
            .update(updates)\
            .eq("id", dataset_id)\
            .execute()

        if not result.data:
            raise NotFoundError(f"Dataset not found: {dataset_id}")

        return DatasetMetadata.from_dict(result.data[0])
