"""
Repository層のテスト
"""
import pytest
from unittest.mock import Mock, MagicMock, patch
import pandas as pd
import io
import joblib

from lib.repositories import (
    DatasetRepository,
    DatasetMetadata,
    ModelRepository,
    ModelMetadata,
    NotFoundError,
    StorageError,
)


class TestDatasetMetadata:
    """DatasetMetadataのテスト"""

    def test_from_dict(self, dataset_metadata):
        """辞書からインスタンスを作成"""
        metadata = DatasetMetadata.from_dict(dataset_metadata)

        assert metadata.id == "test-uuid-123"
        assert metadata.name == "test_dataset"
        assert metadata.source_module == "upload"
        assert metadata.row_count == 100
        assert metadata.column_names == ["col1", "col2", "col3"]

    def test_from_dict_minimal(self):
        """最小限の辞書からインスタンスを作成"""
        data = {
            "id": "uuid",
            "name": "minimal",
            "source_module": "upload",
            "created_at": "2024-01-20T00:00:00Z",
        }
        metadata = DatasetMetadata.from_dict(data)

        assert metadata.id == "uuid"
        assert metadata.row_count == 0
        assert metadata.column_names == []
        assert metadata.description is None


class TestDatasetRepository:
    """DatasetRepositoryのテスト"""

    def test_init_requires_client(self):
        """クライアントなしで初期化するとエラー"""
        with pytest.raises(ValueError, match="Supabase client is required"):
            DatasetRepository(None)

    def test_table_name(self, mock_supabase_client):
        """テーブル名の確認"""
        repo = DatasetRepository(mock_supabase_client)
        assert repo.table_name == "stored_datasets"

    def test_bucket_name(self, mock_supabase_client):
        """バケット名の確認"""
        repo = DatasetRepository(mock_supabase_client)
        assert repo.bucket_name == "datasets"

    def test_save_success(self, mock_supabase_client, sample_dataframe):
        """保存成功"""
        # Setup mocks
        mock_supabase_client.table.return_value.insert.return_value.execute.return_value = Mock(
            data=[{"id": "new-uuid"}]
        )

        repo = DatasetRepository(mock_supabase_client)
        dataset_id = repo.save(
            df=sample_dataframe,
            name="test_dataset",
            source_module="upload",
        )

        assert dataset_id == "new-uuid"

        # Verify table insert was called
        mock_supabase_client.table.assert_any_call("stored_datasets")

        # Verify storage upload was called
        mock_supabase_client.storage.from_.assert_called_with("datasets")

    def test_save_rollback_on_storage_error(self, mock_supabase_client, sample_dataframe):
        """Storage保存失敗時にロールバック"""
        # Setup: insert succeeds, storage fails
        mock_supabase_client.table.return_value.insert.return_value.execute.return_value = Mock(
            data=[{"id": "new-uuid"}]
        )
        mock_supabase_client.storage.from_.return_value.upload.side_effect = Exception("Storage error")

        repo = DatasetRepository(mock_supabase_client)

        with pytest.raises(StorageError):
            repo.save(
                df=sample_dataframe,
                name="test_dataset",
                source_module="upload",
            )

        # Verify delete was called for rollback
        mock_supabase_client.table.return_value.delete.return_value.eq.assert_called()

    def test_load_success(self, mock_supabase_client, sample_dataframe):
        """読み込み成功"""
        # Setup: file info query
        mock_supabase_client.table.return_value.select.return_value.eq.return_value.single.return_value.execute.return_value = Mock(
            data={"storage_path": "uuid/data.parquet", "file_type": "parquet"}
        )

        # Setup: storage download returns parquet bytes
        buffer = io.BytesIO()
        sample_dataframe.to_parquet(buffer, index=False)
        buffer.seek(0)
        mock_supabase_client.storage.from_.return_value.download.return_value = buffer.getvalue()

        repo = DatasetRepository(mock_supabase_client)
        df = repo.load("test-uuid")

        assert len(df) == 3
        assert list(df.columns) == ["id", "name", "value"]

    def test_load_not_found(self, mock_supabase_client):
        """存在しないIDで読み込み"""
        mock_supabase_client.table.return_value.select.return_value.eq.return_value.single.return_value.execute.return_value = Mock(
            data=None
        )

        repo = DatasetRepository(mock_supabase_client)

        with pytest.raises(NotFoundError):
            repo.load("nonexistent-uuid")

    def test_list_all(self, mock_supabase_client, dataset_metadata):
        """一覧取得"""
        mock_supabase_client.table.return_value.select.return_value.order.return_value.range.return_value.execute.return_value = Mock(
            data=[dataset_metadata]
        )

        repo = DatasetRepository(mock_supabase_client)
        results = repo.list_all()

        assert len(results) == 1
        assert results[0].name == "test_dataset"

    def test_list_all_with_filter(self, mock_supabase_client, dataset_metadata):
        """フィルタ付き一覧取得"""
        mock_supabase_client.table.return_value.select.return_value.eq.return_value.order.return_value.range.return_value.execute.return_value = Mock(
            data=[dataset_metadata]
        )

        repo = DatasetRepository(mock_supabase_client)
        results = repo.list_all(source_module="cleansing")

        # eq was called with source_module filter
        mock_supabase_client.table.return_value.select.return_value.eq.assert_called_with(
            "source_module", "cleansing"
        )

    def test_delete_success(self, mock_supabase_client):
        """削除成功"""
        mock_supabase_client.table.return_value.select.return_value.eq.return_value.execute.return_value = Mock(
            data=[{"storage_path": "uuid/data.parquet"}]
        )

        repo = DatasetRepository(mock_supabase_client)
        result = repo.delete("test-uuid")

        assert result is True
        mock_supabase_client.storage.from_.return_value.remove.assert_called()


class TestModelMetadata:
    """ModelMetadataのテスト"""

    def test_from_dict(self, model_metadata):
        """辞書からインスタンスを作成"""
        metadata = ModelMetadata.from_dict(model_metadata)

        assert metadata.id == "model-uuid-456"
        assert metadata.name == "test_model"
        assert metadata.model_type == "linear_regression"
        assert metadata.task_type == "regression"
        assert metadata.features == ["feature1", "feature2"]
        assert metadata.metrics == {"r2": 0.95, "mse": 0.01}


class TestModelRepository:
    """ModelRepositoryのテスト"""

    def test_init_requires_client(self):
        """クライアントなしで初期化するとエラー"""
        with pytest.raises(ValueError, match="Supabase client is required"):
            ModelRepository(None)

    def test_table_name(self, mock_supabase_client):
        """テーブル名の確認"""
        repo = ModelRepository(mock_supabase_client)
        assert repo.table_name == "stored_models"

    def test_bucket_name(self, mock_supabase_client):
        """バケット名の確認"""
        repo = ModelRepository(mock_supabase_client)
        assert repo.bucket_name == "models"

    def test_save_success(self, mock_supabase_client, sample_model):
        """モデル保存成功"""
        mock_supabase_client.table.return_value.insert.return_value.execute.return_value = Mock(
            data=[{"id": "model-uuid"}]
        )

        repo = ModelRepository(mock_supabase_client)
        model_id = repo.save(
            model=sample_model,
            name="test_model",
            model_type="linear_regression",
            task_type="regression",
            features=["x"],
            metrics={"r2": 1.0},
        )

        assert model_id == "model-uuid"
        mock_supabase_client.storage.from_.assert_called_with("models")

    def test_load_success(self, mock_supabase_client, sample_model):
        """モデル読み込み成功"""
        # Setup: file info query
        mock_supabase_client.table.return_value.select.return_value.eq.return_value.single.return_value.execute.return_value = Mock(
            data={"storage_path": "uuid/model.joblib", "format": "joblib"}
        )

        # Setup: storage download returns joblib bytes
        buffer = io.BytesIO()
        joblib.dump(sample_model, buffer)
        buffer.seek(0)
        mock_supabase_client.storage.from_.return_value.download.return_value = buffer.getvalue()

        repo = ModelRepository(mock_supabase_client)
        model = repo.load("test-uuid")

        # Verify it's a LinearRegression model
        assert hasattr(model, "predict")
        assert hasattr(model, "coef_")

    def test_load_not_found(self, mock_supabase_client):
        """存在しないIDで読み込み"""
        mock_supabase_client.table.return_value.select.return_value.eq.return_value.single.return_value.execute.return_value = Mock(
            data=None
        )

        repo = ModelRepository(mock_supabase_client)

        with pytest.raises(NotFoundError):
            repo.load("nonexistent-uuid")

    def test_list_all(self, mock_supabase_client, model_metadata):
        """一覧取得"""
        mock_supabase_client.table.return_value.select.return_value.order.return_value.range.return_value.execute.return_value = Mock(
            data=[model_metadata]
        )

        repo = ModelRepository(mock_supabase_client)
        results = repo.list_all()

        assert len(results) == 1
        assert results[0].name == "test_model"

    def test_find_by_dataset(self, mock_supabase_client, model_metadata):
        """データセットIDでモデル検索"""
        mock_supabase_client.table.return_value.select.return_value.eq.return_value.order.return_value.execute.return_value = Mock(
            data=[model_metadata]
        )

        repo = ModelRepository(mock_supabase_client)
        results = repo.find_by_dataset("test-uuid-123")

        assert len(results) == 1
        mock_supabase_client.table.return_value.select.return_value.eq.assert_called_with(
            "dataset_id", "test-uuid-123"
        )
