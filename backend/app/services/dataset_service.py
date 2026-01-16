import json
import numpy as np
import pandas as pd
from typing import Any
from supabase import Client

from ..schemas.dataset import DatasetCreate, DatasetStats


class DatasetService:
    def __init__(self, db: Client):
        self.db = db

    def get_all(self, limit: int = 100) -> list[dict]:
        response = (
            self.db.table("datasets")
            .select("id, name, description, feature_names, target_name, row_count, created_at, updated_at")
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        return response.data

    def get_by_id(self, dataset_id: str) -> dict | None:
        response = (
            self.db.table("datasets")
            .select("*")
            .eq("id", dataset_id)
            .single()
            .execute()
        )
        return response.data

    def create(self, dataset: DatasetCreate) -> dict:
        data = {
            "name": dataset.name,
            "description": dataset.description,
            "data": json.dumps(dataset.data),
            "feature_names": dataset.feature_names,
            "target_name": dataset.target_name,
            "row_count": len(dataset.data),
        }
        response = self.db.table("datasets").insert(data).execute()
        return response.data[0]

    def delete(self, dataset_id: str) -> bool:
        self.db.table("datasets").delete().eq("id", dataset_id).execute()
        return True

    def get_statistics(self, dataset_id: str) -> list[DatasetStats]:
        dataset = self.get_by_id(dataset_id)
        if not dataset:
            return []

        data = json.loads(dataset["data"]) if isinstance(dataset["data"], str) else dataset["data"]
        df = pd.DataFrame(data)
        target_name = dataset["target_name"]
        stats = []

        for feature in dataset["feature_names"]:
            if feature == target_name:
                continue
            correlation = df[feature].corr(df[target_name])
            stats.append(
                DatasetStats(
                    feature=feature,
                    min=float(df[feature].min()),
                    max=float(df[feature].max()),
                    mean=float(df[feature].mean()),
                    std=float(df[feature].std()),
                    correlation_with_target=float(correlation) if not np.isnan(correlation) else 0.0,
                )
            )

        return stats

    def load_boston_dataset(self) -> dict:
        """ボストン住宅価格データセットを読み込んで保存"""
        from sklearn.datasets import fetch_california_housing

        # 注: ボストンデータセットは非推奨のため、カリフォルニア住宅データを使用
        # または手動でボストンデータを読み込む
        housing = fetch_california_housing()

        feature_names = list(housing.feature_names)
        data = []

        for i in range(len(housing.data)):
            row = {name: float(housing.data[i][j]) for j, name in enumerate(feature_names)}
            row["PRICE"] = float(housing.target[i])
            data.append(row)

        dataset = DatasetCreate(
            name="California Housing Dataset",
            description="California housing prices dataset from scikit-learn",
            data=data,
            feature_names=feature_names,
            target_name="PRICE",
        )

        return self.create(dataset)
