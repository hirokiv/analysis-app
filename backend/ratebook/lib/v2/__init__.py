"""
Ratebook Optimizer V2 - 安定化された最適化エンジン

trust-constr（内点法）× 二段階最適化アプローチ
"""

from .types import (
    RateVector,
    LogRateVector,
    PriceVector,
    ConversionVector,
    GradientVector,
)
from .rate_indexer import RateIndex, RateIndexer
from .sparse_pricing import SparsePricingEngine
from .precomputed_data import PrecomputedData
from .gradients import (
    sigmoid,
    compute_objective_and_gradient,
    compute_constraint_and_gradient,
    ObjectiveResult,
)
from .two_stage_optimizer import (
    OptimizationConfig,
    TwoStageResult,
    TwoStageOptimizer,
)
from .safety import SafetyValidator, SanityCheckResult, clip_rates
from .adapter import RatebookOptimizerV2

__all__ = [
    # Types
    "RateVector",
    "LogRateVector",
    "PriceVector",
    "ConversionVector",
    "GradientVector",
    # Rate Indexer
    "RateIndex",
    "RateIndexer",
    # Pricing
    "SparsePricingEngine",
    # Data
    "PrecomputedData",
    # Gradients
    "sigmoid",
    "compute_objective_and_gradient",
    "compute_constraint_and_gradient",
    "ObjectiveResult",
    # Optimizer
    "OptimizationConfig",
    "TwoStageResult",
    "TwoStageOptimizer",
    # Adapter (V1-compatible interface)
    "RatebookOptimizerV2",
    # Safety
    "SafetyValidator",
    "SanityCheckResult",
    "clip_rates",
]

__version__ = "2.0.0"
