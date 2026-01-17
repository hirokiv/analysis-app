"""
データクレンジングアプリ - ライブラリモジュール

サブディレクトリ構成:
- fix/: 修正関連 (FixRecommender, FixExecutor, FixHistory)
- analysis/: 分析・検出 (IssueAnalyzer, DriftDetector)
- data/: データ処理 (TransformEngine, RecipeManager)
- rules/: カスタムルール (RuleValidator, RuleManager)
"""

from .fix import (
    FixRecommender,
    FixRecommendation,
    FixRiskLevel,
    FixExecutor,
    FixHistory,
    FixHistoryEntry,
    BatchFixPlan,
)
from .analysis import (
    IssueAnalyzer,
    Issue,
    IssueType,
    IssueSeverity,
    ScanResult,
    DriftDetector,
    ColumnDriftReport,
    DriftReport,
    suggest_mappings,
)
from .data import (
    CleansingDB,
    TransformEngine,
    apply_replace,
    apply_fillna,
    apply_drop_column,
    apply_cast_type,
    apply_mapping,
    apply_trim,
    RecipeManager,
    format_step_description,
    generate_sample_data,
)
from .rules import (
    ValidationRule,
    RuleType,
    RuleValidator,
    RuleManager,
    PREDEFINED_RULES,
)

__all__ = [
    # fix
    "FixRecommender",
    "FixRecommendation",
    "FixRiskLevel",
    "FixExecutor",
    "FixHistory",
    "FixHistoryEntry",
    "BatchFixPlan",
    # analysis
    "IssueAnalyzer",
    "Issue",
    "IssueType",
    "IssueSeverity",
    "ScanResult",
    "DriftDetector",
    "ColumnDriftReport",
    "DriftReport",
    "suggest_mappings",
    # data
    "CleansingDB",
    "TransformEngine",
    "apply_replace",
    "apply_fillna",
    "apply_drop_column",
    "apply_cast_type",
    "apply_mapping",
    "apply_trim",
    "RecipeManager",
    "format_step_description",
    "generate_sample_data",
    # rules
    "ValidationRule",
    "RuleType",
    "RuleValidator",
    "RuleManager",
    "PREDEFINED_RULES",
]
