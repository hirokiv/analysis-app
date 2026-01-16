"""
定数・デフォルト設定
"""

# デフォルトのモデル定義（Supabase未接続時のフォールバック）
DEFAULT_MODELS = {
    "linear_regression": {
        "name": "線形回帰 (Linear Regression)",
        "description": "基本的な線形回帰モデル。連続値の予測に使用。解釈性が高い。",
        "task_type": "regression",
        "has_equation": True
    },
    "logistic_regression": {
        "name": "ロジスティック回帰 (Logistic Regression)",
        "description": "二値分類モデル。目的変数を二値化して使用。確率を出力。",
        "task_type": "classification",
        "has_equation": True
    },
    "lightgbm_regressor": {
        "name": "LightGBM (回帰)",
        "description": "勾配ブースティング決定木。高精度だが解釈性が低い。",
        "task_type": "regression",
        "has_equation": False
    },
    "lightgbm_classifier": {
        "name": "LightGBM (分類)",
        "description": "勾配ブースティング決定木。高精度な二値分類。",
        "task_type": "classification",
        "has_equation": False
    },
}

# デフォルトのクラスラベル
DEFAULT_CLASS_LABELS = {
    "class_0": "クラス0",
    "class_1": "クラス1"
}

# デフォルトの目的変数名
DEFAULT_TARGET_NAME = "PRICE"

# LightGBMデフォルトハイパーパラメータ
DEFAULT_LGB_PARAMS = {
    "n_estimators": 100,
    "num_leaves": 31,
    "max_depth": -1,
    "learning_rate": 0.1,
    "min_child_samples": 20,
}
