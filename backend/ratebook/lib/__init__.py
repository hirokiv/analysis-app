"""
Ratebook Optimization - ビジネスロジック
"""

from .demand_model import DemandModel
from .pricing import PricingEngine, Ratebook, RateFactor
from .optimizer import RatebookOptimizer
from .database import RatebookDB
from .sample_data import (
    generate_insurance_sample_data,
    generate_simple_sample_data,
    get_sample_ratebook,
)

# V2 Optimizer (安定化版)
from .v2 import RatebookOptimizerV2

__all__ = [
    "DemandModel",
    "PricingEngine",
    "Ratebook",
    "RateFactor",
    "RatebookOptimizer",
    "RatebookOptimizerV2",  # V2 (trust-constr + 二段階最適化)
    "RatebookDB",
    "generate_insurance_sample_data",
    "generate_simple_sample_data",
    "get_sample_ratebook",
]
