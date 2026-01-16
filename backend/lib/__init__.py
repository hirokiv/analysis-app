"""
ML Demo ライブラリモジュール
"""
from .database import (
    get_supabase_client,
    load_app_setting,
    save_app_setting,
    get_or_create_session_id,
    load_session_from_supabase,
    save_session_to_supabase,
    init_session_state,
)
from .constants import (
    DEFAULT_MODELS,
    DEFAULT_CLASS_LABELS,
    DEFAULT_TARGET_NAME,
    DEFAULT_LGB_PARAMS,
)
from .preprocessing import (
    serialize_model,
    deserialize_model,
    df_to_json,
    json_to_df,
    apply_truncate_percentile,
    apply_truncate_manual,
    apply_dummy_encoding,
    detect_categorical_columns,
)
from .ml_models import (
    create_model,
    train_model,
    predict_single,
)
from .plotting import (
    create_scatter_plot,
    create_correlation_heatmap,
    create_pairplot,
    create_histogram_comparison,
    create_prediction_vs_actual_plot,
    create_confusion_matrix_plot,
    create_roc_curve_plot,
    create_feature_importance_plot,
    create_probability_distribution_plot,
)

__all__ = [
    # Database
    "get_supabase_client",
    "load_app_setting",
    "save_app_setting",
    "get_or_create_session_id",
    "load_session_from_supabase",
    "save_session_to_supabase",
    "init_session_state",
    # Constants
    "DEFAULT_MODELS",
    "DEFAULT_CLASS_LABELS",
    "DEFAULT_TARGET_NAME",
    "DEFAULT_LGB_PARAMS",
    # Preprocessing
    "serialize_model",
    "deserialize_model",
    "df_to_json",
    "json_to_df",
    "apply_truncate_percentile",
    "apply_truncate_manual",
    "apply_dummy_encoding",
    "detect_categorical_columns",
    # ML Models
    "create_model",
    "train_model",
    "predict_single",
    # Plotting
    "create_scatter_plot",
    "create_correlation_heatmap",
    "create_pairplot",
    "create_histogram_comparison",
    "create_prediction_vs_actual_plot",
    "create_confusion_matrix_plot",
    "create_roc_curve_plot",
    "create_feature_importance_plot",
    "create_probability_distribution_plot",
]
