LarrardのRatebook Optimizationを合成ローンデータ（前回の設計）に適用するための**支配方程式（数理モデル）と、それを実装するPythonコードスニペット**を提示します。

ここでは、最適化ソルバー（`scipy.optimize`）が解釈可能な形に問題を定式化します。

---

# 1. 支配方程式 (Governing Equations)

ローンポートフォリオの期待収益最大化問題を以下のように定式化します。

### 1.1 目的関数：期待純収益の最大化

全対象顧客 $i \in \{1, \ldots, n\}$ に対する、リスク調整後の期待収益（Expected Net Interest Income）の総和を最大化します。

$$
\max_{\boldsymbol{\rho}} \sum_{i=1}^{n} P(\text{take-up}_i \mid r_i(\boldsymbol{\rho})) \times L_i \times (r_i(\boldsymbol{\rho}) - C_i)
$$

ここで、各変数の定義は以下の通りです。

* **$r_i(\boldsymbol{\rho})$**: 最適化後の提示金利（Proposed Rate）。
* **$C_i$**: 損益分岐点コスト（Hurdle Rate）。$C_i = \text{CoF} + \text{PD}_i \times \text{LGD} + \epsilon$
* **$\boldsymbol{\rho} = (\rho_1, \ldots, \rho_k)$**: 最適化対象のレートブック係数ベクトル（乗率）。

### 1.2 レートブック構造（価格決定式）

Larrardの手法に従い、基準価格（現行価格やベース価格）に対して、属性ごとの**乗率（Multiplier）**を掛けて最終金利を決定します。

$$
r_i(\boldsymbol{\rho}) = r_i^{\text{ref}} \times \prod_{j=1}^{k} \rho_j^{x_{ij}}
$$

* $r_i^{\text{ref}}$: 参照金利（現在の提示金利、または標準プライス）。
* $\rho_j$: 属性 $j$（例：信用ランク）の水準（例：Rank A）に対する係数。初期値はすべて $1.0$。

### 1.3 需要モデル（Demand Function）

金利の変化に対する成約確率の変動をロジスティック回帰モデルで表現します。

$$
P(\text{take-up}_i \mid r_i) = \sigma(\beta_0 + \beta_r \cdot r_i + \boldsymbol{\beta}_X \cdot \mathbf{X}_i) = \frac{1}{1 + e^{-(\beta_0 + \beta_r r_i + \boldsymbol{\beta}_X \cdot \mathbf{X}_i)}}
$$

* $\beta_r$: 金利感応度（通常は負の値）。事前に学習済みモデルから取得して固定します。
* $\beta_0 + \boldsymbol{\beta}_X \cdot \mathbf{X}_i$: 金利以外の属性によるベースの成約スコア。

---

# 2. 実装コードスニペット (Python)

このコードは、前回の合成データセット (`df`) がロード済みであることを前提としています。

### 準備：ライブラリとデータ前処理

```python
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import OneHotEncoder

# --- 0. データ準備 (合成データ df を使用) ---
# カテゴリカル変数をレートブックの「因子」として定義
ratebook_factors = ['loan_term', 'loan_purpose'] 
# ※実際にはCredit Scoreもビン分割('score_bin')して因子に含めるべき

# ダミー変数化 (Optimizationでどのbetaを使うか特定するため)
encoder = OneHotEncoder(sparse_output=False)
X_factors = encoder.fit_transform(df[ratebook_factors])
feature_names = encoder.get_feature_names_out(ratebook_factors)
n_coeffs = len(feature_names) # 最適化する係数の数

# --- 1. リスク & コスト計算 (Technical Price) ---
# Cost = CoF + (PD * LGD) + Opex (簡易化のためPDは既知とする)
# 実際はここでPDモデルの予測値を使う: df['pred_pd'] = pd_model.predict_proba(...)
df['hurdle_rate'] = df['cost_of_funds'] + (df['true_pd'] * 0.6) + 0.01

# --- 2. 需要モデルの学習 (Demand Modeling) ---
# 成約確率 P(Takeup) を予測するモデル。
# 重要: 'offered_rate' の係数(弾力性)を取得することが目的。
X_demand = df[['offered_rate', 'credit_score', 'loan_amount']] # 簡易化
y_demand = df['is_taken']

demand_model = LogisticRegression(solver='lbfgs')
demand_model.fit(X_demand, y_demand)

# モデル係数の抽出
intercept = demand_model.intercept_[0]
coef_rate = demand_model.coef_[0][0] # 金利の係数 (これが弾力性シグナル)
coef_others = demand_model.coef_[0][1:] # その他の変数の係数

# ベーススコアの事前計算 (金利以外の部分)
# Score = Intercept + (Coef_Others * X_Others)
# 最適化ループ内でこれを再計算しないように固定値化する
base_scores = intercept + X_demand.iloc[:, 1:].dot(coef_others).values

```

### 最適化エンジンのコア実装

```python
# --- 3. 最適化エンジンの定義 ---

def calculate_new_rates(betas, reference_rates, X_matrix):
    """
    現在の係数 betas に基づいて、全顧客の金利を計算する
    Rate_new = Rate_ref * (beta_factor1 * beta_factor2 ...)
    ※ 計算安定化のため、対数空間で計算して exp に戻す実装も一般的
    """
    # X_matrix は OneHotベクトル。該当する beta を抽出して掛け合わせる。
    # shape: (n_samples, n_coeffs) @ (n_coeffs,) -> (n_samples,)
    # 線形結合ではなく「乗算」なので、logをとって内積計算し、expで戻す
    
    # log(Rate_new) = log(Rate_ref) + X @ log(betas)
    log_betas = np.log(betas + 1e-9) # ゼロ除算防止
    log_multipliers = X_matrix.dot(log_betas)
    new_rates = reference_rates * np.exp(log_multipliers)
    
    return new_rates

def objective_function(betas):
    """
    目的関数: Total Expected Margin の最大化
    (minimize なので マイナスを返す)
    """
    # 1. 新しい金利を算出
    new_rates = calculate_new_rates(betas, df['offered_rate'].values, X_factors)
    
    # 2. 制約: 金利は法定制限(例:20%)以下、かつコスト以上(逆ざや防止)
    # ※ここではソフトペナルティやboundsで扱うが、計算用にclipする
    new_rates = np.clip(new_rates, df['hurdle_rate'].values, 0.20)
    
    # 3. 需要(成約確率)を予測
    # logit = base_score + (coef_rate * new_rate)
    logits = base_scores + (coef_rate * new_rates)
    probs = 1 / (1 + np.exp(-logits))
    
    # 4. 期待マージン = (Rate - Cost) * Amount * Prob
    margins = (new_rates - df['hurdle_rate'].values)
    expected_profit = np.sum(margins * df['loan_amount'].values * probs)
    
    return -expected_profit # 最大化したいので符号反転

# --- 4. 制約条件と実行 ---

# 初期値: すべての係数 = 1.0 (現状維持)
initial_betas = np.ones(n_coeffs)

# 係数の範囲制約 (各カテゴリのレートを 80% ~ 120% の間で変動させる)
bounds = [(0.8, 1.2) for _ in range(n_coeffs)]

# ボリューム制約 (オプション): 予想成約件数が現状の95%以上であること
current_volume = df['is_taken'].sum()
def volume_constraint(betas):
    new_rates = calculate_new_rates(betas, df['offered_rate'].values, X_factors)
    logits = base_scores + (coef_rate * new_rates)
    probs = 1 / (1 + np.exp(-logits))
    return np.sum(probs) - (current_volume * 0.95)

constraints = [
    {'type': 'ineq', 'fun': volume_constraint}
]

# 最適化実行
print("Optimizing Ratebook...")
result = minimize(
    objective_function, 
    initial_betas, 
    method='SLSQP', 
    bounds=bounds,
    constraints=constraints,
    options={'disp': True, 'maxiter': 100}
)

# --- 5. 結果の適用 ---
optimized_betas = result.x
print("\nOptimization Success:", result.success)
print("Optimized Multipliers:")
for name, beta in zip(feature_names, optimized_betas):
    print(f"  {name}: {beta:.4f}")

```

### コードのポイント解説

1. **対数変換による乗算の実装**:
レートブック係数は乗算（掛け算）で効いてきますが、行列演算で高速化するために `log(Rate) = log(Base) + log(Beta)` の形にして内積 (`dot`) で計算しています。
2. **`base_scores` の事前計算**:
最適化ループの中で毎回ロジスティック回帰の全推論を行うと計算コストが高すぎます。金利以外の変数はループ内で変化しないため、事前にスコア（`base_scores`）を計算して固定し、ループ内では金利による変動分だけを加算します。
3. **Hurdle Rate (Cost) の重要性**:
目的関数の `(new_rates - hurdle_rate)` が非常に重要です。ここが精緻でないと、AIは「金利を極限まで下げて成約数を稼ぐ（赤字受注する）」解を出してしまいます。これを防ぐために `hurdle_rate` を下限としてクリップするか、赤字の場合にペナルティを与える設計にしています。