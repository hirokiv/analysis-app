import json
import pickle
import base64
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from supabase import Client

from ..schemas.model import ModelTrainRequest, TrainResult


class ModelService:
    def __init__(self, db: Client):
        self.db = db

    def get_all(self, limit: int = 100) -> list[dict]:
        response = (
            self.db.table("models")
            .select("id, dataset_id, name, model_type, r2_score, mse, mae, features_used, test_size, created_at")
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        return response.data

    def get_by_id(self, model_id: str) -> dict | None:
        response = (
            self.db.table("models")
            .select("*")
            .eq("id", model_id)
            .single()
            .execute()
        )
        return response.data

    def train(self, request: ModelTrainRequest, dataset: dict) -> TrainResult:
        # データの準備
        data = json.loads(dataset["data"]) if isinstance(dataset["data"], str) else dataset["data"]
        df = pd.DataFrame(data)

        target_name = dataset["target_name"]
        X = df[request.features].values
        y = df[target_name].values

        # データ分割
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=request.test_size, random_state=42
        )

        # モデル学習
        model = LinearRegression()
        model.fit(X_train, y_train)

        # 予測と評価
        y_pred = model.predict(X_test)
        r2 = r2_score(y_test, y_pred)
        mse = mean_squared_error(y_test, y_pred)
        mae = mean_absolute_error(y_test, y_pred)

        # 係数を辞書形式で
        coefficients = {
            feature: float(coef)
            for feature, coef in zip(request.features, model.coef_)
        }

        # モデルのシリアライズ
        model_binary = base64.b64encode(pickle.dumps(model)).decode("utf-8")

        # モデル名の生成
        model_name = request.name or f"Model_{len(request.features)}features"

        # データベースに保存
        model_data = {
            "dataset_id": request.dataset_id,
            "name": model_name,
            "model_type": "linear_regression",
            "coefficients": json.dumps(coefficients),
            "intercept": float(model.intercept_),
            "r2_score": float(r2),
            "mse": float(mse),
            "mae": float(mae),
            "features_used": request.features,
            "test_size": request.test_size,
            "model_binary": model_binary,
        }

        response = self.db.table("models").insert(model_data).execute()
        saved_model = response.data[0]

        return TrainResult(
            model_id=saved_model["id"],
            r2_score=r2,
            mse=mse,
            mae=mae,
            coefficients=coefficients,
            intercept=float(model.intercept_),
            train_size=len(X_train),
            test_size=len(X_test),
        )

    def delete(self, model_id: str) -> bool:
        self.db.table("models").delete().eq("id", model_id).execute()
        return True

    def load_model(self, model_id: str) -> LinearRegression | None:
        """保存されたモデルを読み込む"""
        model_data = self.get_by_id(model_id)
        if not model_data or not model_data.get("model_binary"):
            return None

        model_binary = base64.b64decode(model_data["model_binary"])
        return pickle.loads(model_binary)
