# Ratebook Optimization 実装チェックリスト

> **方針**: `trust-constr`（内点法）× 二段階最適化
> **優先事項**: 性能と保守性

---

## Phase 1: 数理モデルとデータ構造設計

### 1.1 対数空間パラメータ化

**目的**: 乗算を加算に変換し、数値安定性と収束速度を向上

- [ ] 決定変数を `θ = log(r)` として定義
- [ ] 価格計算を対数空間で実行

```python
# backend/ratebook/lib/optimizer_v2.py

import numpy as np
from numpy.typing import NDArray

class LogSpaceRates:
    """対数空間でのレート係数管理"""

    def __init__(self, rates: NDArray[np.float64]):
        """
        Parameters
        ----------
        rates : NDArray[np.float64]
            元のレート係数 r (正の値)
        """
        self._log_rates = np.log(rates)

    @property
    def log_rates(self) -> NDArray[np.float64]:
        """対数レート θ = log(r)"""
        return self._log_rates

    @log_rates.setter
    def log_rates(self, theta: NDArray[np.float64]):
        self._log_rates = theta

    @property
    def rates(self) -> NDArray[np.float64]:
        """元のレート係数 r = exp(θ)"""
        return np.exp(self._log_rates)

    def to_bounds(
        self,
        initial_rates: NDArray[np.float64],
        limit: float = 0.2
    ) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        """
        対数空間での境界制約を計算

        r_lower = r_init * (1 - limit)
        r_upper = r_init * (1 + limit)

        対数空間:
        θ_lower = log(r_lower)
        θ_upper = log(r_upper)
        """
        r_lower = np.maximum(initial_rates * (1 - limit), 1e-6)
        r_upper = initial_rates * (1 + limit)

        return np.log(r_lower), np.log(r_upper)
```

### 1.2 基準カテゴリの固定 (Reference Constraint)

**目的**: 多重共線性を排除し、識別可能性を確保

- [ ] 各因子の最初のカテゴリを基準（θ = 0）として固定
- [ ] 最適化対象から除外

```python
# backend/ratebook/lib/rate_indexer.py

from dataclasses import dataclass
from typing import Optional
import numpy as np
from numpy.typing import NDArray

@dataclass
class RateIndex:
    """レート係数のインデックス管理"""
    factor_name: str
    category: str
    is_reference: bool  # 基準カテゴリか
    full_index: int     # 全係数でのインデックス
    opt_index: Optional[int]  # 最適化変数でのインデックス (基準はNone)


class RateIndexer:
    """
    レート係数のインデックス管理

    基準カテゴリを除外した最適化変数と、
    全係数のマッピングを管理する。
    """

    def __init__(
        self,
        factors: list[dict],  # [{"name": str, "categories": list[str]}]
        reference_strategy: str = "first"  # "first" or "largest"
    ):
        self.factors = factors
        self.reference_strategy = reference_strategy
        self._build_index()

    def _build_index(self):
        """インデックスを構築"""
        self.indices: list[RateIndex] = []
        self.opt_to_full: list[int] = []  # opt_index -> full_index
        self.full_to_opt: dict[int, Optional[int]] = {}  # full_index -> opt_index

        full_idx = 0
        opt_idx = 0

        for factor in self.factors:
            categories = factor["categories"]
            # 基準カテゴリの決定
            ref_cat = categories[0] if self.reference_strategy == "first" else None

            for cat in categories:
                is_ref = (cat == ref_cat)

                self.indices.append(RateIndex(
                    factor_name=factor["name"],
                    category=cat,
                    is_reference=is_ref,
                    full_index=full_idx,
                    opt_index=None if is_ref else opt_idx,
                ))

                self.full_to_opt[full_idx] = None if is_ref else opt_idx

                if not is_ref:
                    self.opt_to_full.append(full_idx)
                    opt_idx += 1

                full_idx += 1

        self.n_full = full_idx
        self.n_opt = opt_idx

    def opt_to_full_rates(
        self,
        theta_opt: NDArray[np.float64]
    ) -> NDArray[np.float64]:
        """
        最適化変数から全レート係数（対数空間）を復元

        基準カテゴリは θ = 0 (r = 1.0)
        """
        theta_full = np.zeros(self.n_full)
        for i, full_idx in enumerate(self.opt_to_full):
            theta_full[full_idx] = theta_opt[i]
        return theta_full

    def full_to_opt_rates(
        self,
        theta_full: NDArray[np.float64]
    ) -> NDArray[np.float64]:
        """全レート係数から最適化変数を抽出"""
        return theta_full[self.opt_to_full]

    @property
    def reference_indices(self) -> list[int]:
        """基準カテゴリのインデックス"""
        return [idx.full_index for idx in self.indices if idx.is_reference]

    @property
    def optimization_indices(self) -> list[int]:
        """最適化対象のインデックス"""
        return self.opt_to_full
```

### 1.3 スパース行列の活用

**目的**: 大規模データでのメモリ効率と計算速度の向上

- [ ] One-Hot特徴量行列をCSR形式で保持
- [ ] 価格計算を行列演算で実行

```python
# backend/ratebook/lib/sparse_pricing.py

import numpy as np
from numpy.typing import NDArray
from scipy import sparse
import pandas as pd

class SparsePricingEngine:
    """
    スパース行列を用いた価格計算エンジン

    価格計算（対数空間）:
        log(P) = log(P_base) + X @ θ

    ここで:
        X: (n_customers, n_rates) のスパース行列（One-Hot）
        θ: (n_rates,) の対数レート係数
    """

    def __init__(
        self,
        base_price: float,
        factor_columns: list[str],  # DataFrameでの因子列名
    ):
        self.log_base_price = np.log(base_price)
        self.factor_columns = factor_columns
        self._X: Optional[sparse.csr_matrix] = None
        self._category_mapping: dict[str, dict[str, int]] = {}

    def fit(
        self,
        customers: pd.DataFrame,
        rate_indexer: "RateIndexer",
    ) -> sparse.csr_matrix:
        """
        顧客データからスパース特徴量行列を構築

        Parameters
        ----------
        customers : pd.DataFrame
            顧客データ（因子列を含む）
        rate_indexer : RateIndexer
            レートインデックス管理

        Returns
        -------
        sparse.csr_matrix
            (n_customers, n_full_rates) のスパース行列
        """
        n_customers = len(customers)
        n_rates = rate_indexer.n_full

        # COO形式で構築
        rows = []
        cols = []
        data = []

        for idx_info in rate_indexer.indices:
            factor_name = idx_info.factor_name
            category = idx_info.category
            col_idx = idx_info.full_index

            if factor_name in customers.columns:
                # このカテゴリに属する顧客の行インデックス
                mask = customers[factor_name] == category
                matching_rows = np.where(mask)[0]

                rows.extend(matching_rows)
                cols.extend([col_idx] * len(matching_rows))
                data.extend([1.0] * len(matching_rows))

        self._X = sparse.csr_matrix(
            (data, (rows, cols)),
            shape=(n_customers, n_rates),
            dtype=np.float64
        )

        return self._X

    def calculate_log_prices(
        self,
        theta: NDArray[np.float64]
    ) -> NDArray[np.float64]:
        """
        対数価格を計算

        log(P) = log(P_base) + X @ θ
        """
        if self._X is None:
            raise RuntimeError("fit() must be called first")

        return self.log_base_price + self._X.dot(theta)

    def calculate_prices(
        self,
        theta: NDArray[np.float64]
    ) -> NDArray[np.float64]:
        """
        価格を計算

        P = exp(log(P_base) + X @ θ)
        """
        return np.exp(self.calculate_log_prices(theta))
```

### 1.4 事前計算の最適化

- [ ] ループ内で不変な値を初期化時に計算
- [ ] 参照価格、コストをクラス属性として保持

```python
# backend/ratebook/lib/precomputed_data.py

from dataclasses import dataclass
import numpy as np
from numpy.typing import NDArray
from scipy import sparse

@dataclass
class PrecomputedData:
    """
    最適化ループ内で不変なデータを事前計算

    これらは __init__ 時に一度だけ計算され、
    各イテレーションで再利用される。
    """
    # 顧客数
    n_customers: int

    # スパース特徴量行列 (n_customers, n_rates)
    X: sparse.csr_matrix

    # コスト (n_customers,)
    costs: NDArray[np.float64]

    # 参照価格 (n_customers,) - price_ratio計算用
    reference_prices: NDArray[np.float64]

    # 対数ベース価格
    log_base_price: float

    # 需要モデルの係数
    beta_0: float  # 切片
    beta_1: float  # price_ratio係数

    # 目標ボリューム (制約あり時)
    target_volume: Optional[float] = None

    def __post_init__(self):
        """派生データを計算"""
        # 参照価格の対数
        self.log_reference_prices = np.log(self.reference_prices)

    @classmethod
    def from_dataframe(
        cls,
        customers: pd.DataFrame,
        costs: pd.Series,
        pricing_engine: "SparsePricingEngine",
        demand_model: "DemandModel",
        rate_indexer: "RateIndexer",
        volume_target: Optional[float] = None,
    ) -> "PrecomputedData":
        """DataFrameから事前計算データを構築"""
        n = len(customers)

        # スパース行列を構築
        X = pricing_engine.fit(customers, rate_indexer)

        # 参照価格 = コスト × 1.25
        reference_prices = costs.values * 1.25

        # 目標ボリューム
        target_vol = volume_target * n if volume_target is not None else None

        return cls(
            n_customers=n,
            X=X,
            costs=costs.values,
            reference_prices=reference_prices,
            log_base_price=pricing_engine.log_base_price,
            beta_0=demand_model.intercept,
            beta_1=demand_model.price_coefficient or 0.0,
            target_volume=target_vol,
        )
```

---

## Phase 2: 最適化エンジン実装

### 2.1 解析的勾配の実装

**目的**: 数値微分の排除による高速化と安定性向上

- [ ] 目的関数の勾配を解析的に導出
- [ ] JAXまたは手動で実装

#### 数式導出

**目的関数:**

$$
L(\theta) = -\sum_i P_i(\theta) \times (\text{price}_i(\theta) - \text{cost}_i)
$$

ここで:

- $P_i(\theta) = \sigma(\beta_0 + \beta_1 \times \text{price\_ratio}_i(\theta))$ （成約確率）
- $\text{price\_ratio}_i(\theta) = \text{price}_i(\theta) / \text{ref\_price}_i$
- $\text{price}_i(\theta) = \exp(\log_{\text{base}} + X_i \cdot \theta)$

**勾配の連鎖律:**

$$
\frac{\partial L}{\partial \theta_j} = -\sum_i \left[ \frac{\partial P_i}{\partial \theta_j} \times \text{margin}_i + P_i \times \frac{\partial \text{price}_i}{\partial \theta_j} \right]
$$

**各偏微分:**

$$
\frac{\partial \text{price}_i}{\partial \theta_j} = X_{ij} \times \text{price}_i
$$

$$
\frac{\partial P_i}{\partial \theta_j} = P_i (1-P_i) \beta_1 \frac{X_{ij} \times \text{price}_i}{\text{ref\_price}_i}
$$

```python
# backend/ratebook/lib/gradients.py

import numpy as np
from numpy.typing import NDArray
from scipy import sparse
from dataclasses import dataclass

@dataclass
class ObjectiveResult:
    """目的関数と勾配の計算結果"""
    loss: float
    gradient: NDArray[np.float64]
    margin: float
    cvr: float
    prices: NDArray[np.float64]
    conversions: NDArray[np.float64]


def sigmoid(x: NDArray[np.float64]) -> NDArray[np.float64]:
    """数値安定なシグモイド関数"""
    return np.where(
        x >= 0,
        1 / (1 + np.exp(-x)),
        np.exp(x) / (1 + np.exp(x))
    )


def compute_objective_and_gradient(
    theta: NDArray[np.float64],
    data: "PrecomputedData",
    return_gradient: bool = True,
) -> ObjectiveResult:
    """
    目的関数と勾配を同時計算

    Parameters
    ----------
    theta : NDArray[np.float64]
        対数レート係数 (n_rates,)
    data : PrecomputedData
        事前計算データ
    return_gradient : bool
        勾配を計算するか

    Returns
    -------
    ObjectiveResult
        目的関数値と勾配
    """
    # Forward pass
    # log_prices = log_base + X @ theta
    log_prices = data.log_base_price + data.X.dot(theta)
    prices = np.exp(log_prices)

    # price_ratio = price / ref_price
    price_ratio = prices / data.reference_prices

    # logit = beta_0 + beta_1 * price_ratio
    logit = data.beta_0 + data.beta_1 * price_ratio

    # P = sigmoid(logit)
    P = sigmoid(logit)

    # margin = P * (price - cost)
    margin_per_customer = P * (prices - data.costs)
    total_margin = margin_per_customer.sum()

    # Loss (最小化) = -total_margin
    loss = -total_margin

    # 勾配計算
    gradient = None
    if return_gradient:
        # ∂P/∂price_ratio = P * (1-P) * beta_1
        dP_dpr = P * (1 - P) * data.beta_1

        # ∂price_ratio/∂price = 1 / ref_price
        dpr_dprice = 1 / data.reference_prices

        # ∂price/∂theta_j = X_ij * price_i
        # (これは下でスパース演算する)

        # 各項の係数を計算
        # ∂L/∂theta_j = -Σᵢ [dP/dtheta_j * margin_i + P_i * dprice/dtheta_j]
        #             = -Σᵢ [dP_dpr_i * dpr_dprice_i * dprice_dtheta_ij * (price_i - cost_i)
        #                    + P_i * dprice_dtheta_ij]
        #
        # dprice_dtheta_ij = X_ij * price_i

        # 第1項の係数 (CVR変化による)
        coef_cvr = dP_dpr * dpr_dprice * (prices - data.costs)
        # 第2項の係数 (価格変化による)
        coef_price = P

        # 合計係数
        coef = coef_cvr + coef_price

        # ∂L/∂theta_j = -Σᵢ coef_i * X_ij * price_i
        #             = -(X.T @ (coef * price))
        gradient = -data.X.T.dot(coef * prices)

    return ObjectiveResult(
        loss=loss,
        gradient=gradient,
        margin=total_margin,
        cvr=P.mean(),
        prices=prices,
        conversions=P,
    )


def compute_constraint_and_gradient(
    theta: NDArray[np.float64],
    data: "PrecomputedData",
) -> tuple[float, NDArray[np.float64]]:
    """
    ボリューム制約と勾配を計算

    制約: g(θ) = Σᵢ Pᵢ(θ) - target_volume >= 0

    Returns
    -------
    tuple[float, NDArray]
        (制約値, 勾配)
    """
    if data.target_volume is None:
        return 0.0, np.zeros_like(theta)

    # Forward pass
    log_prices = data.log_base_price + data.X.dot(theta)
    prices = np.exp(log_prices)
    price_ratio = prices / data.reference_prices
    logit = data.beta_0 + data.beta_1 * price_ratio
    P = sigmoid(logit)

    # 制約値
    constraint = P.sum() - data.target_volume

    # 勾配
    # ∂g/∂theta_j = Σᵢ ∂P_i/∂theta_j
    #             = Σᵢ P_i(1-P_i) * beta_1 * (1/ref_i) * X_ij * price_i
    dP_dpr = P * (1 - P) * data.beta_1
    dpr_dprice = 1 / data.reference_prices
    coef = dP_dpr * dpr_dprice

    gradient = data.X.T.dot(coef * prices)

    return constraint, gradient
```

#### JAXによる自動微分（代替案）

```python
# backend/ratebook/lib/jax_optimizer.py

"""
JAXを使用した自動微分版（オプション）

インストール: uv add jax jaxlib
"""

try:
    import jax
    import jax.numpy as jnp
    from jax import grad, jit
    JAX_AVAILABLE = True
except ImportError:
    JAX_AVAILABLE = False


if JAX_AVAILABLE:
    @jit
    def objective_jax(
        theta: jnp.ndarray,
        X_data: jnp.ndarray,
        X_indices: jnp.ndarray,
        X_indptr: jnp.ndarray,
        n_customers: int,
        log_base_price: float,
        reference_prices: jnp.ndarray,
        costs: jnp.ndarray,
        beta_0: float,
        beta_1: float,
    ) -> float:
        """JAX版目的関数"""
        # スパース行列の乗算をインデックス操作で実現
        # (実際の実装ではjax.experimental.sparseを使用)
        log_prices = log_base_price + jnp.zeros(n_customers)

        for i in range(n_customers):
            start, end = X_indptr[i], X_indptr[i+1]
            for j in range(start, end):
                col = X_indices[j]
                log_prices = log_prices.at[i].add(theta[col])

        prices = jnp.exp(log_prices)
        price_ratio = prices / reference_prices
        logit = beta_0 + beta_1 * price_ratio
        P = jax.nn.sigmoid(logit)
        margin = jnp.sum(P * (prices - costs))

        return -margin

    # 自動微分で勾配関数を生成
    gradient_jax = jit(grad(objective_jax))
```

### 2.2 二段階最適化の実装

- [ ] Stage 1: 実現可能解の探索
- [ ] Stage 2: マージン最大化

```python
# backend/ratebook/lib/two_stage_optimizer.py

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import minimize, NonlinearConstraint, Bounds
from dataclasses import dataclass
from typing import Optional, Callable
import time

@dataclass
class OptimizationConfig:
    """最適化設定"""
    # 収束判定
    gtol: float = 1e-8
    xtol: float = 1e-8

    # 反復上限
    max_iter_stage1: int = 500
    max_iter_stage2: int = 1000

    # 信頼領域
    initial_tr_radius: float = 1.0

    # ログレベル (0=silent, 1=summary, 2=detail)
    verbose: int = 1


@dataclass
class TwoStageResult:
    """二段階最適化の結果"""
    success: bool
    theta: NDArray[np.float64]
    rates: NDArray[np.float64]

    # Stage 1 結果
    stage1_success: bool
    stage1_iterations: int
    stage1_message: str

    # Stage 2 結果
    stage2_success: bool
    stage2_iterations: int
    stage2_message: str

    # 最終評価
    final_margin: float
    final_cvr: float
    constraint_satisfied: bool

    # 計測
    total_time: float
    stage1_time: float
    stage2_time: float


class TwoStageOptimizer:
    """
    二段階最適化エンジン

    Stage 1: 制約違反の最小化（実現可能解の探索）
    Stage 2: マージン最大化（制約を維持）
    """

    def __init__(
        self,
        data: "PrecomputedData",
        rate_indexer: "RateIndexer",
        config: OptimizationConfig = None,
    ):
        self.data = data
        self.rate_indexer = rate_indexer
        self.config = config or OptimizationConfig()

        self._history: list[dict] = []

    def optimize(
        self,
        initial_theta: NDArray[np.float64],
        bounds: tuple[NDArray[np.float64], NDArray[np.float64]],
    ) -> TwoStageResult:
        """
        二段階最適化を実行

        Parameters
        ----------
        initial_theta : NDArray[np.float64]
            初期対数レート係数（最適化変数のみ）
        bounds : tuple[NDArray, NDArray]
            (下限, 上限) の対数空間での境界

        Returns
        -------
        TwoStageResult
        """
        start_time = time.time()
        self._history = []

        theta_lb, theta_ub = bounds
        scipy_bounds = Bounds(theta_lb, theta_ub)

        # ========== Stage 1: 実現可能解の探索 ==========
        stage1_start = time.time()

        if self.data.target_volume is not None:
            stage1_result = self._run_stage1(
                initial_theta, scipy_bounds
            )
            theta_feasible = stage1_result.x
            stage1_success = stage1_result.success
            stage1_message = stage1_result.message
            stage1_iter = stage1_result.nit
        else:
            # 制約なしの場合はスキップ
            theta_feasible = initial_theta
            stage1_success = True
            stage1_message = "No volume constraint"
            stage1_iter = 0

        stage1_time = time.time() - stage1_start

        # ========== Stage 2: マージン最大化 ==========
        stage2_start = time.time()

        stage2_result = self._run_stage2(
            theta_feasible, scipy_bounds
        )

        theta_optimal = stage2_result.x
        stage2_success = stage2_result.success
        stage2_message = stage2_result.message
        stage2_iter = stage2_result.nit

        stage2_time = time.time() - stage2_start

        # ========== 最終評価 ==========
        theta_full = self.rate_indexer.opt_to_full_rates(theta_optimal)
        final_result = compute_objective_and_gradient(
            theta_full, self.data, return_gradient=False
        )

        constraint_satisfied = True
        if self.data.target_volume is not None:
            constraint_satisfied = (
                final_result.conversions.sum() >=
                self.data.target_volume * 0.99
            )

        total_time = time.time() - start_time

        return TwoStageResult(
            success=stage1_success and stage2_success,
            theta=theta_optimal,
            rates=np.exp(theta_full),
            stage1_success=stage1_success,
            stage1_iterations=stage1_iter,
            stage1_message=stage1_message,
            stage2_success=stage2_success,
            stage2_iterations=stage2_iter,
            stage2_message=stage2_message,
            final_margin=final_result.margin,
            final_cvr=final_result.cvr,
            constraint_satisfied=constraint_satisfied,
            total_time=total_time,
            stage1_time=stage1_time,
            stage2_time=stage2_time,
        )

    def _run_stage1(
        self,
        theta0: NDArray[np.float64],
        bounds: Bounds,
    ):
        """
        Stage 1: 制約違反の最小化

        目的: min ||max(0, target_vol - volume)||²
        """
        def stage1_objective(theta_opt):
            theta_full = self.rate_indexer.opt_to_full_rates(theta_opt)
            constraint, _ = compute_constraint_and_gradient(
                theta_full, self.data
            )
            # 制約違反量（負の場合のみペナルティ）
            violation = max(0, -constraint)
            return violation ** 2

        def stage1_gradient(theta_opt):
            theta_full = self.rate_indexer.opt_to_full_rates(theta_opt)
            constraint, grad_full = compute_constraint_and_gradient(
                theta_full, self.data
            )
            if constraint >= 0:
                return np.zeros_like(theta_opt)
            # ∂(violation²)/∂θ = 2 * violation * ∂violation/∂θ
            #                  = 2 * (-constraint) * (-∂constraint/∂θ)
            #                  = -2 * constraint * ∂constraint/∂θ
            grad_opt = self.rate_indexer.full_to_opt_rates(grad_full)
            return -2 * constraint * grad_opt

        return minimize(
            stage1_objective,
            theta0,
            method='trust-constr',
            jac=stage1_gradient,
            bounds=bounds,
            options={
                'verbose': self.config.verbose,
                'gtol': self.config.gtol,
                'xtol': self.config.xtol,
                'maxiter': self.config.max_iter_stage1,
                'initial_tr_radius': self.config.initial_tr_radius,
            },
        )

    def _run_stage2(
        self,
        theta0: NDArray[np.float64],
        bounds: Bounds,
    ):
        """
        Stage 2: マージン最大化（制約付き）
        """
        def objective(theta_opt):
            theta_full = self.rate_indexer.opt_to_full_rates(theta_opt)
            result = compute_objective_and_gradient(
                theta_full, self.data, return_gradient=False
            )
            self._history.append({
                'margin': result.margin,
                'cvr': result.cvr,
            })
            return result.loss

        def gradient(theta_opt):
            theta_full = self.rate_indexer.opt_to_full_rates(theta_opt)
            result = compute_objective_and_gradient(
                theta_full, self.data, return_gradient=True
            )
            return self.rate_indexer.full_to_opt_rates(result.gradient)

        # ボリューム制約
        constraints = []
        if self.data.target_volume is not None:
            def constraint_fun(theta_opt):
                theta_full = self.rate_indexer.opt_to_full_rates(theta_opt)
                val, _ = compute_constraint_and_gradient(
                    theta_full, self.data
                )
                return val

            def constraint_jac(theta_opt):
                theta_full = self.rate_indexer.opt_to_full_rates(theta_opt)
                _, grad_full = compute_constraint_and_gradient(
                    theta_full, self.data
                )
                return self.rate_indexer.full_to_opt_rates(grad_full)

            constraints.append(NonlinearConstraint(
                constraint_fun,
                lb=0.0,  # volume >= target
                ub=np.inf,
                jac=constraint_jac,
            ))

        return minimize(
            objective,
            theta0,
            method='trust-constr',
            jac=gradient,
            bounds=bounds,
            constraints=constraints,
            options={
                'verbose': self.config.verbose,
                'gtol': self.config.gtol,
                'xtol': self.config.xtol,
                'maxiter': self.config.max_iter_stage2,
                'initial_tr_radius': self.config.initial_tr_radius,
            },
        )
```

### 2.3 trust-constr 設定

- [ ] 適切なオプションを設定
- [ ] Hessian近似はBFGS/SR1を使用

```python
# backend/ratebook/lib/solver_config.py

"""
scipy.optimize.minimize trust-constr の推奨設定
"""

TRUST_CONSTR_OPTIONS = {
    # ログレベル
    # 0: silent, 1: summary, 2: detailed, 3: very detailed
    'verbose': 2,

    # 勾配の収束判定（小さいほど厳密）
    'gtol': 1e-8,

    # パラメータ変化の収束判定
    'xtol': 1e-8,

    # 最大反復回数
    'maxiter': 1000,

    # 信頼領域の初期半径
    # 大きすぎると発散、小さすぎると収束が遅い
    'initial_tr_radius': 1.0,

    # バリア法パラメータ（内点法用）
    'barrier_tol': 1e-8,

    # 有限差分のステップサイズ（勾配を与えない場合）
    # 解析的勾配を使うので不要だが参考として
    # 'finite_diff_rel_step': None,
}

# Hessianの近似（明示的に計算しない）
# None を指定すると BFGS 近似が使われる
HESSIAN_APPROXIMATION = None  # or 'SR1'
```

---

## Phase 3: コード品質と保守性

### 3.1 型ヒント

- [ ] numpy.typing を使用
- [ ] 入出力の次元と型を明示

```python
# backend/ratebook/lib/types.py

from typing import TypeAlias, Optional, Protocol
import numpy as np
from numpy.typing import NDArray

# 型エイリアス
RateVector: TypeAlias = NDArray[np.float64]  # (n_rates,)
LogRateVector: TypeAlias = NDArray[np.float64]  # (n_rates,)
PriceVector: TypeAlias = NDArray[np.float64]  # (n_customers,)
ConversionVector: TypeAlias = NDArray[np.float64]  # (n_customers,)
GradientVector: TypeAlias = NDArray[np.float64]  # (n_rates,)


class DemandModelProtocol(Protocol):
    """需要モデルのインターフェース"""

    @property
    def intercept(self) -> float: ...

    @property
    def price_coefficient(self) -> Optional[float]: ...

    def predict_conversion(self, X: NDArray) -> ConversionVector: ...


class PricingEngineProtocol(Protocol):
    """価格計算エンジンのインターフェース"""

    def calculate_prices(self, theta: LogRateVector) -> PriceVector: ...

    def calculate_log_prices(self, theta: LogRateVector) -> PriceVector: ...
```

### 3.2 クラス分離

- [ ] OptimizationProblem（純粋な計算ロジック）
- [ ] OptimizationRunner（データ管理と実行）

```python
# backend/ratebook/lib/optimization_problem.py

"""
最適化問題の定義（状態を持たない純粋関数群）
"""

from dataclasses import dataclass
import numpy as np
from numpy.typing import NDArray

@dataclass(frozen=True)
class OptimizationProblem:
    """
    最適化問題の定義（イミュータブル）

    状態を持たず、同じ入力に対して常に同じ出力を返す。
    """
    n_customers: int
    n_rates: int
    log_base_price: float
    beta_0: float
    beta_1: float

    def objective(
        self,
        theta: NDArray[np.float64],
        X: "sparse.csr_matrix",
        reference_prices: NDArray[np.float64],
        costs: NDArray[np.float64],
    ) -> float:
        """目的関数（マイナス総マージン）"""
        log_prices = self.log_base_price + X.dot(theta)
        prices = np.exp(log_prices)
        price_ratio = prices / reference_prices
        logit = self.beta_0 + self.beta_1 * price_ratio
        P = 1 / (1 + np.exp(-logit))
        return -np.sum(P * (prices - costs))

    def gradient(
        self,
        theta: NDArray[np.float64],
        X: "sparse.csr_matrix",
        reference_prices: NDArray[np.float64],
        costs: NDArray[np.float64],
    ) -> NDArray[np.float64]:
        """目的関数の勾配"""
        # ... (実装は gradients.py と同様)
        pass
```

```python
# backend/ratebook/lib/optimization_runner.py

"""
最適化の実行管理
"""

from dataclasses import dataclass, field
from typing import Optional
import pandas as pd
import numpy as np
from datetime import datetime

@dataclass
class OptimizationRunner:
    """
    最適化の実行とデータ管理

    状態を持ち、実行履歴やデータを管理する。
    """
    # 入力データ
    customers: pd.DataFrame
    costs: pd.Series
    ratebook: "Ratebook"
    demand_model: "DemandModel"

    # 設定
    config: "OptimizationConfig" = None

    # 実行履歴
    _runs: list[dict] = field(default_factory=list)

    def run(
        self,
        volume_target: Optional[float] = None,
        rate_change_limit: float = 0.2,
    ) -> "TwoStageResult":
        """最適化を実行"""
        # 1. 事前計算データを構築
        # 2. 二段階最適化を実行
        # 3. 結果を履歴に保存
        # 4. 結果を返す
        pass

    @property
    def last_run(self) -> Optional[dict]:
        """直近の実行結果"""
        return self._runs[-1] if self._runs else None
```

### 3.3 単体テスト

- [ ] 勾配チェック
- [ ] 自明なケースのテスト

```python
# backend/ratebook/tests/test_gradients.py

"""
勾配計算のテスト
"""

import pytest
import numpy as np
from scipy.optimize import check_grad
from scipy import sparse

from ratebook.lib.gradients import (
    compute_objective_and_gradient,
    compute_constraint_and_gradient,
)
from ratebook.lib.precomputed_data import PrecomputedData


class TestGradients:
    """勾配計算のテスト"""

    @pytest.fixture
    def sample_data(self):
        """テスト用データ"""
        n_customers = 100
        n_rates = 5

        # ランダムなスパース行列
        X = sparse.random(n_customers, n_rates, density=0.3, format='csr')

        return PrecomputedData(
            n_customers=n_customers,
            X=X,
            costs=np.random.uniform(100, 200, n_customers),
            reference_prices=np.random.uniform(125, 250, n_customers),
            log_base_price=np.log(150),
            beta_0=2.0,
            beta_1=-1.5,
            target_volume=n_customers * 0.5,
        )

    def test_objective_gradient_check(self, sample_data):
        """目的関数の勾配をcheck_gradで検証"""
        theta = np.random.randn(sample_data.X.shape[1]) * 0.1

        def func(x):
            result = compute_objective_and_gradient(
                x, sample_data, return_gradient=False
            )
            return result.loss

        def grad(x):
            result = compute_objective_and_gradient(
                x, sample_data, return_gradient=True
            )
            return result.gradient

        error = check_grad(func, grad, theta)
        assert error < 1e-5, f"Gradient error too large: {error}"

    def test_constraint_gradient_check(self, sample_data):
        """制約関数の勾配を検証"""
        theta = np.random.randn(sample_data.X.shape[1]) * 0.1

        def func(x):
            val, _ = compute_constraint_and_gradient(x, sample_data)
            return val

        def grad(x):
            _, g = compute_constraint_and_gradient(x, sample_data)
            return g

        error = check_grad(func, grad, theta)
        assert error < 1e-5, f"Constraint gradient error: {error}"

    def test_zero_elasticity_maximizes_price(self, sample_data):
        """
        価格弾力性が0の場合、価格を上限まで上げる

        これは自明なケースのテスト
        """
        # beta_1 = 0 (弾力性なし)
        data_no_elasticity = PrecomputedData(
            n_customers=sample_data.n_customers,
            X=sample_data.X,
            costs=sample_data.costs,
            reference_prices=sample_data.reference_prices,
            log_base_price=sample_data.log_base_price,
            beta_0=sample_data.beta_0,
            beta_1=0.0,  # 弾力性なし
            target_volume=None,  # 制約なし
        )

        # 勾配は常に負（価格を上げるほど利益増）
        theta = np.zeros(sample_data.X.shape[1])
        result = compute_objective_and_gradient(
            theta, data_no_elasticity, return_gradient=True
        )

        # 勾配がすべて負（または0）であることを確認
        # （価格を上げる方向が利益を増やす）
        assert np.all(result.gradient <= 1e-10)


class TestTwoStageOptimizer:
    """二段階最適化のテスト"""

    def test_feasible_solution_found(self, sample_data):
        """Stage 1で実現可能解が見つかる"""
        # ... テスト実装
        pass

    def test_constraint_satisfied_after_optimization(self, sample_data):
        """最適化後に制約が満たされている"""
        # ... テスト実装
        pass

    def test_margin_improves_from_initial(self, sample_data):
        """初期値からマージンが改善する"""
        # ... テスト実装
        pass
```

```python
# backend/ratebook/tests/test_integration.py

"""
統合テスト
"""

import pytest
import numpy as np
import pandas as pd

from ratebook.lib import (
    RatebookOptimizer,
    DemandModel,
    PricingEngine,
    Ratebook,
    RateFactor,
)


class TestOptimizationIntegration:
    """最適化の統合テスト"""

    @pytest.fixture
    def sample_setup(self):
        """テスト用のセットアップ"""
        # サンプルレートブック
        ratebook = Ratebook(
            name="test",
            base_price=100.0,
        )
        ratebook.add_factor(RateFactor(
            name="age",
            categories=["young", "middle", "senior"],
            rates={"young": 0.8, "middle": 1.0, "senior": 1.3},
        ))

        # サンプル顧客データ
        np.random.seed(42)
        n = 500
        customers = pd.DataFrame({
            "age": np.random.choice(["young", "middle", "senior"], n),
        })
        costs = pd.Series(np.random.uniform(50, 100, n))

        return ratebook, customers, costs

    def test_optimization_improves_margin(self, sample_setup):
        """最適化でマージンが改善する"""
        ratebook, customers, costs = sample_setup

        # ... テスト実装
        pass

    def test_optimization_respects_bounds(self, sample_setup):
        """最適化結果が境界制約を満たす"""
        # ... テスト実装
        pass
```

---

## Phase 4: 安全装置と運用

### 4.1 事後クリッピングとサニティチェック

- [ ] 最終出力前のクリッピング
- [ ] 異常値検知とアラート

```python
# backend/ratebook/lib/safety.py

"""
安全装置と検証ロジック
"""

from dataclasses import dataclass
from typing import Optional
import numpy as np
from numpy.typing import NDArray
import logging

logger = logging.getLogger(__name__)


@dataclass
class SanityCheckResult:
    """サニティチェック結果"""
    passed: bool
    warnings: list[str]
    errors: list[str]
    metrics: dict


class SafetyValidator:
    """
    最適化結果の安全性検証
    """

    def __init__(
        self,
        max_price_change_pct: float = 30.0,
        max_cvr_change_pct: float = 20.0,
        max_margin_change_pct: float = 50.0,
    ):
        self.max_price_change_pct = max_price_change_pct
        self.max_cvr_change_pct = max_cvr_change_pct
        self.max_margin_change_pct = max_margin_change_pct

    def validate(
        self,
        initial_metrics: dict,
        optimized_metrics: dict,
    ) -> SanityCheckResult:
        """
        最適化前後の指標を比較し、異常を検出

        Parameters
        ----------
        initial_metrics : dict
            初期状態の指標 (avg_price, cvr, margin)
        optimized_metrics : dict
            最適化後の指標

        Returns
        -------
        SanityCheckResult
        """
        warnings = []
        errors = []

        # 価格変化チェック
        price_change = abs(
            optimized_metrics['avg_price'] - initial_metrics['avg_price']
        ) / initial_metrics['avg_price'] * 100

        if price_change > self.max_price_change_pct:
            errors.append(
                f"Price change {price_change:.1f}% exceeds limit "
                f"{self.max_price_change_pct}%"
            )
        elif price_change > self.max_price_change_pct * 0.7:
            warnings.append(
                f"Price change {price_change:.1f}% is high"
            )

        # CVR変化チェック
        cvr_change = abs(
            optimized_metrics['cvr'] - initial_metrics['cvr']
        ) / initial_metrics['cvr'] * 100

        if cvr_change > self.max_cvr_change_pct:
            errors.append(
                f"CVR change {cvr_change:.1f}% exceeds limit "
                f"{self.max_cvr_change_pct}%"
            )

        # マージン変化チェック（大幅な改善も要警告）
        margin_change = (
            optimized_metrics['margin'] - initial_metrics['margin']
        ) / abs(initial_metrics['margin']) * 100

        if abs(margin_change) > self.max_margin_change_pct:
            msg = (
                f"Margin change {margin_change:.1f}% exceeds limit "
                f"±{self.max_margin_change_pct}%"
            )
            if margin_change < 0:
                errors.append(msg)
            else:
                warnings.append(msg + " (improvement)")

        # 負のマージンチェック
        if optimized_metrics['margin'] < 0 and initial_metrics['margin'] >= 0:
            errors.append("Margin became negative after optimization")

        passed = len(errors) == 0

        return SanityCheckResult(
            passed=passed,
            warnings=warnings,
            errors=errors,
            metrics={
                'price_change_pct': price_change,
                'cvr_change_pct': cvr_change,
                'margin_change_pct': margin_change,
            },
        )


def clip_rates(
    rates: NDArray[np.float64],
    lower: NDArray[np.float64],
    upper: NDArray[np.float64],
    log_violations: bool = True,
) -> NDArray[np.float64]:
    """
    レート係数を境界内にクリップ

    ソルバーの数値誤差で境界を微小に越える場合があるため、
    最終出力前に必ずクリップする。
    """
    clipped = np.clip(rates, lower, upper)

    if log_violations:
        lower_violations = np.sum(rates < lower)
        upper_violations = np.sum(rates > upper)

        if lower_violations > 0 or upper_violations > 0:
            logger.warning(
                f"Clipped {lower_violations} lower and "
                f"{upper_violations} upper bound violations"
            )

    return clipped
```

### 4.2 再現性の確保

- [ ] 乱数シードの固定・記録
- [ ] バージョン管理

```python
# backend/ratebook/lib/reproducibility.py

"""
再現性確保のためのユーティリティ
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
import numpy as np
import hashlib
import json


@dataclass
class OptimizationContext:
    """
    最適化の実行コンテキスト

    再現性のために、実行時の全パラメータを記録
    """
    # 実行時刻
    timestamp: str = field(
        default_factory=lambda: datetime.now().isoformat()
    )

    # 乱数シード
    random_seed: Optional[int] = None

    # コードバージョン
    code_version: str = "1.0.0"

    # レートブック情報
    ratebook_id: Optional[str] = None
    ratebook_version: int = 1

    # ソルバー設定
    solver_config: dict = field(default_factory=dict)

    # データハッシュ（入力データの整合性確認用）
    data_hash: Optional[str] = None

    def set_random_seed(self, seed: Optional[int] = None):
        """乱数シードを設定"""
        if seed is None:
            seed = np.random.randint(0, 2**31)

        self.random_seed = seed
        np.random.seed(seed)

    def compute_data_hash(self, *arrays: np.ndarray) -> str:
        """入力データのハッシュを計算"""
        hasher = hashlib.sha256()
        for arr in arrays:
            hasher.update(arr.tobytes())
        self.data_hash = hasher.hexdigest()[:16]
        return self.data_hash

    def to_dict(self) -> dict:
        """辞書に変換（DB保存用）"""
        return {
            "timestamp": self.timestamp,
            "random_seed": self.random_seed,
            "code_version": self.code_version,
            "ratebook_id": self.ratebook_id,
            "ratebook_version": self.ratebook_version,
            "solver_config": self.solver_config,
            "data_hash": self.data_hash,
        }
```

```python
# backend/ratebook/lib/version.py

"""
バージョン情報
"""

__version__ = "2.0.0"

# 変更履歴
CHANGELOG = {
    "2.0.0": "trust-constr + 二段階最適化への移行",
    "1.0.0": "SLSQP版（初期実装）",
}
```

---

## 開発タイムライン

| Week | Phase | 主要タスク |
|------|-------|----------|
| 1 | Core Logic | 対数空間変換、勾配計算実装、`check_grad`テスト通過 |
| 2 | Solver | `trust-constr`組込み、二段階最適化フロー実装 |
| 3 | Safety | ビジネス制約、サニティチェック、フェイルセーフ追加 |
| 4 | E2E Test | 合成データでのパフォーマンステスト、パラメータチューニング |

---

## ファイル構成（目標）

```
backend/ratebook/lib/
├── __init__.py
├── types.py              # 型定義
├── rate_indexer.py       # レートインデックス管理
├── sparse_pricing.py     # スパース価格計算
├── precomputed_data.py   # 事前計算データ
├── gradients.py          # 勾配計算
├── two_stage_optimizer.py # 二段階最適化
├── solver_config.py      # ソルバー設定
├── safety.py             # 安全装置
├── reproducibility.py    # 再現性
├── version.py            # バージョン
└── optimizer_v2.py       # 新オプティマイザー（統合）

backend/ratebook/tests/
├── test_gradients.py     # 勾配テスト
├── test_optimizer.py     # オプティマイザーテスト
└── test_integration.py   # 統合テスト
```
