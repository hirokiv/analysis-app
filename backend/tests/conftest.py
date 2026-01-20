"""
Pytest fixtures for backend tests
"""
import pytest
from unittest.mock import Mock, MagicMock
from datetime import datetime
import pandas as pd
import io


@pytest.fixture
def mock_supabase_client():
    """Supabaseクライアントのモック"""
    client = Mock()

    # Table mock
    table_mock = Mock()
    client.table.return_value = table_mock
    table_mock.select.return_value = table_mock
    table_mock.insert.return_value = table_mock
    table_mock.update.return_value = table_mock
    table_mock.delete.return_value = table_mock
    table_mock.eq.return_value = table_mock
    table_mock.single.return_value = table_mock
    table_mock.order.return_value = table_mock
    table_mock.range.return_value = table_mock

    # Storage mock
    storage_mock = Mock()
    client.storage.from_.return_value = storage_mock

    return client


@pytest.fixture
def sample_dataframe():
    """サンプルDataFrame"""
    return pd.DataFrame({
        "id": [1, 2, 3],
        "name": ["Alice", "Bob", "Charlie"],
        "value": [10.0, 20.0, 30.0],
    })


@pytest.fixture
def sample_model():
    """サンプルモデル（LinearRegression）"""
    from sklearn.linear_model import LinearRegression
    model = LinearRegression()
    # 簡単なフィットを行う
    X = [[1], [2], [3]]
    y = [1, 2, 3]
    model.fit(X, y)
    return model


@pytest.fixture
def dataset_metadata():
    """サンプルデータセットメタデータ"""
    return {
        "id": "test-uuid-123",
        "name": "test_dataset",
        "description": "Test dataset",
        "source_module": "upload",
        "row_count": 100,
        "column_names": ["col1", "col2", "col3"],
        "created_at": "2024-01-20T12:00:00Z",
        "created_by": "test_user",
    }


@pytest.fixture
def model_metadata():
    """サンプルモデルメタデータ"""
    return {
        "id": "model-uuid-456",
        "name": "test_model",
        "model_type": "linear_regression",
        "task_type": "regression",
        "features": ["feature1", "feature2"],
        "target_column": "target",
        "metrics": {"r2": 0.95, "mse": 0.01},
        "hyperparameters": {"fit_intercept": True},
        "dataset_id": "test-uuid-123",
        "created_at": "2024-01-20T12:00:00Z",
        "created_by": "test_user",
    }
