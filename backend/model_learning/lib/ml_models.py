"""
機械学習モデルの学習・予測ロジック
"""
import numpy as np
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    r2_score, mean_squared_error, mean_absolute_error,
    accuracy_score, precision_score, recall_score, f1_score,
    confusion_matrix, roc_curve, auc
)
from lightgbm import LGBMRegressor, LGBMClassifier

from lib.constants import DEFAULT_LGB_PARAMS


def create_model(model_type: str, lgb_params: dict = None):
    """モデルインスタンスを作成"""
    if model_type == "linear_regression":
        return LinearRegression()
    elif model_type == "logistic_regression":
        return LogisticRegression(max_iter=1000, random_state=42)
    elif model_type == "lightgbm_regressor":
        params = lgb_params or DEFAULT_LGB_PARAMS
        return LGBMRegressor(
            n_estimators=params.get("n_estimators", 100),
            num_leaves=params.get("num_leaves", 31),
            max_depth=params.get("max_depth", -1),
            learning_rate=params.get("learning_rate", 0.1),
            min_child_samples=params.get("min_child_samples", 20),
            random_state=42,
            verbose=-1
        )
    elif model_type == "lightgbm_classifier":
        params = lgb_params or DEFAULT_LGB_PARAMS
        return LGBMClassifier(
            n_estimators=params.get("n_estimators", 100),
            num_leaves=params.get("num_leaves", 31),
            max_depth=params.get("max_depth", -1),
            learning_rate=params.get("learning_rate", 0.1),
            min_child_samples=params.get("min_child_samples", 20),
            random_state=42,
            verbose=-1
        )
    else:
        raise ValueError(f"Unknown model type: {model_type}")


def train_model(model, X_train, y_train, X_test, y_test, model_type: str,
                selected_features: list, lgb_params: dict = None,
                binarize_threshold: float = None):
    """
    モデルを学習し、評価結果を返す

    Returns:
        dict: 学習結果を含む辞書
    """
    model.fit(X_train, y_train)

    # 予測
    y_train_pred = model.predict(X_train)
    y_test_pred = model.predict(X_test)

    # タスクタイプを判定
    task_type = "classification" if model_type in ["logistic_regression", "lightgbm_classifier"] else "regression"

    if task_type == "regression":
        return _evaluate_regression(
            model, X_train, y_train, X_test, y_test,
            y_train_pred, y_test_pred, selected_features, lgb_params, model_type
        )
    else:
        return _evaluate_classification(
            model, X_train, y_train, X_test, y_test,
            y_train_pred, y_test_pred, selected_features, lgb_params,
            model_type, binarize_threshold
        )


def _evaluate_regression(model, X_train, y_train, X_test, y_test,
                         y_train_pred, y_test_pred, selected_features,
                         lgb_params, model_type):
    """回帰モデルの評価"""
    return {
        "task_type": "regression",
        # 訓練データの評価
        "train_r2": r2_score(y_train, y_train_pred),
        "train_mse": mean_squared_error(y_train, y_train_pred),
        "train_mae": mean_absolute_error(y_train, y_train_pred),
        # テストデータの評価
        "test_r2": r2_score(y_test, y_test_pred),
        "test_mse": mean_squared_error(y_test, y_test_pred),
        "test_mae": mean_absolute_error(y_test, y_test_pred),
        # モデルパラメータ
        "coefficients": dict(zip(selected_features, model.coef_)) if hasattr(model, 'coef_') else None,
        "intercept": model.intercept_ if hasattr(model, 'intercept_') else None,
        # LightGBM用
        "feature_importances": dict(zip(selected_features, model.feature_importances_)) if hasattr(model, 'feature_importances_') else None,
        "hyperparameters": lgb_params if model_type.startswith("lightgbm") else None,
        # データ
        "y_train": y_train,
        "y_train_pred": y_train_pred,
        "y_test": y_test,
        "y_test_pred": y_test_pred,
        "train_size": len(X_train),
        "test_size": len(X_test)
    }


def _evaluate_classification(model, X_train, y_train, X_test, y_test,
                             y_train_pred, y_test_pred, selected_features,
                             lgb_params, model_type, binarize_threshold):
    """分類モデルの評価"""
    # 予測確率
    y_train_pred_proba = model.predict_proba(X_train)[:, 1] if hasattr(model, 'predict_proba') else None
    y_test_pred_proba = model.predict_proba(X_test)[:, 1] if hasattr(model, 'predict_proba') else None

    # ROC曲線
    fpr, tpr, _ = roc_curve(y_test, y_test_pred_proba) if y_test_pred_proba is not None else (None, None, None)
    test_roc_auc = auc(fpr, tpr) if fpr is not None else None

    train_fpr, train_tpr, _ = roc_curve(y_train, y_train_pred_proba) if y_train_pred_proba is not None else (None, None, None)
    train_roc_auc = auc(train_fpr, train_tpr) if train_fpr is not None else None

    return {
        "task_type": "classification",
        # 訓練データの評価
        "train_accuracy": accuracy_score(y_train, y_train_pred),
        "train_precision": precision_score(y_train, y_train_pred, zero_division=0),
        "train_recall": recall_score(y_train, y_train_pred, zero_division=0),
        "train_f1": f1_score(y_train, y_train_pred, zero_division=0),
        "train_roc_auc": train_roc_auc,
        "train_confusion_matrix": confusion_matrix(y_train, y_train_pred),
        # テストデータの評価
        "test_accuracy": accuracy_score(y_test, y_test_pred),
        "test_precision": precision_score(y_test, y_test_pred, zero_division=0),
        "test_recall": recall_score(y_test, y_test_pred, zero_division=0),
        "test_f1": f1_score(y_test, y_test_pred, zero_division=0),
        "test_roc_auc": test_roc_auc,
        "test_confusion_matrix": confusion_matrix(y_test, y_test_pred),
        "fpr": fpr,
        "tpr": tpr,
        # モデルパラメータ
        "coefficients": dict(zip(selected_features, model.coef_[0])) if hasattr(model, 'coef_') else None,
        "intercept": model.intercept_[0] if hasattr(model, 'intercept_') else None,
        # LightGBM用
        "feature_importances": dict(zip(selected_features, model.feature_importances_)) if hasattr(model, 'feature_importances_') else None,
        "hyperparameters": lgb_params if model_type.startswith("lightgbm") else None,
        # データ
        "y_train": y_train,
        "y_train_pred": y_train_pred,
        "y_test": y_test,
        "y_test_pred": y_test_pred,
        "y_test_pred_proba": y_test_pred_proba,
        "train_size": len(X_train),
        "test_size": len(X_test),
        "binarize_threshold": binarize_threshold
    }


def predict_single(model, input_values: dict, features_used: list, task_type: str):
    """
    単一データポイントの予測

    Returns:
        dict: 予測結果
    """
    X_input = np.array([[input_values[f] for f in features_used]])

    if task_type == "regression":
        prediction = model.predict(X_input)[0]
        return {
            "type": "regression",
            "value": prediction,
            "input_values": input_values.copy()
        }
    else:
        prediction = model.predict(X_input)[0]
        probability = model.predict_proba(X_input)[0] if hasattr(model, 'predict_proba') else None
        return {
            "type": "classification",
            "value": prediction,
            "probability": probability,
            "input_values": input_values.copy()
        }
