# Ratebook Optimization - 仕様書

## 1. 最適化問題の定式化

### 1.1 目的関数（最大化）

$$
\max_{r} \sum_{i=1}^{n} P(\text{conversion}_i) \times (\text{Price}_i - \text{Cost}_i)
$$

ここで：
- $P(\text{conversion}_i) = \sigma(\beta_0 + \beta_1 \times \text{price\_ratio}_i)$
- $\sigma(x) = \frac{1}{1 + e^{-x}}$ （シグモイド関数）

### 1.2 決定変数

$$
r = [r_1, r_2, \ldots, r_k] \quad \text{（レート係数ベクトル）}
$$

例：`[age_young, age_middle, age_senior, region_urban, region_rural, ...]`

### 1.3 価格計算

$$
\text{Price}_i = \text{base\_price} \times \prod_{j} r_j^{x_{ij}}
$$

$$
\text{price\_ratio}_i = \frac{\text{Price}_i}{\text{Cost}_i \times 1.25}
$$

- $x_{ij} \in \{0, 1\}$: 顧客iが因子jのカテゴリに属するか
- 基準価格 = Cost × 1.25（25%マージン想定）

### 1.4 制約条件

**境界制約（レート変動幅）：**

$$
r_j^{(0)} \times (1 - \text{limit}) \leq r_j \leq r_j^{(0)} \times (1 + \text{limit})
$$

- デフォルト: limit = 0.2（±20%）

**CVR下限制約（ボリューム目標 γ）：**

$$
\frac{1}{n} \sum_{i=1}^{n} P(\text{conversion}_i) \geq \gamma
$$

---

## 2. 現在の実装

### 2.1 最適化アルゴリズム

| 項目 | 設定 |
|------|------|
| 手法 | SLSQP (Sequential Least Squares Programming) |
| ライブラリ | `scipy.optimize.minimize` |
| 勾配計算 | 有限差分法（自動） |
| ステップサイズ | ライン探索（自動） |
| 最大反復回数 | 2000 |
| 収束判定 | ftol = 1e-10 |

### 2.2 制約処理

1. **一次最適化**: SLSQP の不等式制約として処理
2. **フォールバック**: 制約未達の場合、ペナルティ法で再最適化

```python
# ペナルティ関数
L(r) = -Margin(r) + penalty_weight × max(0, γn - Volume(r))
```

### 2.3 コード構造

```
backend/ratebook/lib/
├── optimizer.py      # RatebookOptimizer クラス
├── pricing.py        # PricingEngine（価格計算）
├── demand_model.py   # DemandModel（CVR予測）
└── database.py       # RatebookDB（結果保存）
```

### 2.4 主要クラス

```python
class RatebookOptimizer:
    def optimize(
        self,
        customers: pd.DataFrame,      # 顧客データ
        costs: pd.Series,             # 顧客ごとのコスト
        feature_columns: list[str],   # 特徴量列
        reference_prices: np.ndarray, # 基準価格
    ) -> OptimizationResult
```

---

## 3. 課題と改善提案

### 3.1 現在の課題

| 課題 | 詳細 |
|------|------|
| 収束不安定 | γが初期CVRより高い場合、実現可能解を見つけにくい |
| 局所解 | 単一初期点からの最適化では局所解に陥りやすい |
| ステップ制御不可 | SLSQPの内部でステップサイズが決まるため調整困難 |
| デバッグ困難 | 各イテレーションでの挙動が見えにくい |

### 3.2 改善提案

#### 提案A: Augmented Lagrangian法

```python
# 拡張ラグランジュ関数
L(r, λ, ρ) = -Margin(r)
           + λ × g(r)
           + (ρ/2) × max(0, g(r))²

# ここで g(r) = γn - Volume(r)（制約違反量）
```

**アルゴリズム：**
1. r を固定して λ, ρ を更新
2. λ, ρ を固定して r を最適化
3. 収束まで繰り返し

**利点：**
- 制約の扱いが安定
- 大規模問題にスケール

**欠点：**
- 実装が複雑
- ハイパーパラメータ（ρの更新則）の調整が必要

---

#### 提案B: 勾配降下法（手動実装）

```python
# 更新則
r_new = r - α × ∇Loss(r)

# 損失関数（制約をペナルティ化）
Loss(r) = -Margin(r) + λ × max(0, γn - Volume(r))²

# 勾配（数値微分）
∇Loss(r) ≈ [Loss(r + εeⱼ) - Loss(r - εeⱼ)] / (2ε)
```

**ハイパーパラメータ：**
- α: 学習率（例: 0.01）
- λ: ペナルティ重み（例: 1e4）
- ε: 数値微分のステップ（例: 1e-6）

**利点：**
- ステップサイズを完全制御
- 各イテレーションの挙動を可視化可能
- デバッグしやすい

**欠点：**
- 収束が遅い可能性
- 学習率の調整が必要

---

#### 提案C: 内点法 (Interior Point / Trust-Constr)

```python
from scipy.optimize import minimize

result = minimize(
    objective,
    x0=initial_rates,
    method='trust-constr',  # 内点法
    bounds=bounds,
    constraints=nonlinear_constraint,
    options={
        'maxiter': 1000,
        'gtol': 1e-8,
    }
)
```

**利点：**
- 大規模問題に強い
- 収束が安定
- 不等式制約の扱いが得意

**欠点：**
- 計算コストが高い
- SLSQPより遅い場合がある

---

#### 提案D: 二段階最適化

```python
# Stage 1: 実現可能解の探索
# 目的: CVR制約を満たす解を見つける
r_feasible = find_feasible_solution(target_cvr=γ)

# Stage 2: マージン最大化
# 目的: 制約を維持しながらマージンを最大化
r_optimal = maximize_margin(starting_from=r_feasible)
```

**利点：**
- 実現可能領域を確実に見つける
- 高γでも解が見つかりやすい

**欠点：**
- 二段階で最適解を逃す可能性
- 計算時間が2倍

---

## 4. 推奨実装

### 4.1 短期的改善

**提案B（勾配降下法）** を推奨：
- 実装がシンプル
- デバッグしやすい
- イテレーションの可視化が容易

### 4.2 実装例

```python
def optimize_gradient_descent(
    self,
    customers, costs, feature_columns,
    learning_rate=0.01,
    penalty_weight=1e4,
    max_iter=1000,
    tol=1e-6,
):
    r = initial_rates.copy()
    history = []

    for iteration in range(max_iter):
        # 現在の目的関数値
        margin, cvr = evaluate(r)
        constraint_violation = max(0, target_cvr - cvr)
        loss = -margin + penalty_weight * constraint_violation**2

        # 勾配計算（数値微分）
        grad = numerical_gradient(r, loss_function)

        # 更新
        r_new = r - learning_rate * grad
        r_new = np.clip(r_new, bounds.lb, bounds.ub)  # 境界制約

        # 履歴記録
        history.append({
            'iteration': iteration,
            'margin': margin,
            'cvr': cvr,
            'loss': loss,
            'step_size': np.linalg.norm(r_new - r),
        })

        # 収束判定
        if np.linalg.norm(r_new - r) < tol:
            break

        r = r_new

    return r, history
```

---

## 5. 参考文献

- Larrard et al. "Insurance Pricing Optimization"
- Boyd & Vandenberghe "Convex Optimization"
- Nocedal & Wright "Numerical Optimization"
