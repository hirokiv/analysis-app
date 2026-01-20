# Ratebook Optimization - 実装仕様設計書

## 1. 概要 (Overview)

本システムは、Alexandre de Larrard氏の論文「Commercial price optimization strategies in car insurance」に基づく**Ratebook Optimization（レートブック最適化）**を実装するものである。

個別の顧客ごとに価格を決定する「Individual Optimization」とは異なり、本手法では**レートブック（料率表）の各係数（Rate）を直接最適化**し、セグメントごとの最適な乗率を算出する。

### 1.1 システム構成

```
ratebook/
├── SPECIFICATION.md     # 本ドキュメント
├── __init__.py
├── lib/
│   ├── __init__.py
│   ├── optimizer.py     # 最適化エンジン
│   ├── demand_model.py  # 需要モデル（ロジスティック回帰ベース）
│   ├── pricing.py       # 価格計算ロジック
│   └── constraints.py   # 制約条件
├── views/
│   ├── __init__.py
│   ├── model_loader.py      # DBからモデルをロード・弾力性可視化
│   ├── ratebook_editor.py   # レートブック編集UI
│   ├── optimizer_tab.py     # 最適化実行タブ
│   └── results_tab.py       # 結果表示・分析タブ
└── tests/
    └── ...
```

### 1.2 MLデモアプリとの連携

既存のMLデモアプリ（`streamlit_app.py`）で学習したロジスティック回帰モデルを**需要モデル（Demand Function）**として活用する：

- **Conversion Rate（成約確率）**: ロジスティック回帰で予測
- **Price Elasticity（価格弾力性）**: モデル係数から導出

## 2. 数理モデル仕様 (Mathematical Model Specification)

### 2.1 価格決定式 (Pricing Formula)

価格は、基準価格に対し、各属性に対応するレート係数を乗算して算出する：

$$
P_i = P_{\text{base}} \times \prod_j (r_j)^{x_{ij}}
$$

- $P_i$: 顧客 i の価格
- $P_{\text{base}}$: 基準価格
- $r_j$: レート係数（因子 j）
- $x_{ij}$: ダミー変数（顧客 i が因子 j に該当する場合1、それ以外0）

**対数変換形式**:

$$
\log(P_i) = \log(P_{\text{base}}) + \sum_j x_{ij} \times \log(r_j)
$$

### 2.2 需要モデル (Demand Function)

ロジスティック回帰モデルを使用して成約確率を予測：

$$
P(\text{conversion}) = \sigma(\beta_0 + \beta_{\text{price}} \times P + \sum_k \beta_k \times X_k)
$$

- $\sigma$: シグモイド関数
- $\beta_{\text{price}}$: 価格弾力性係数（通常は負の値）
- $X_k$: 価格以外の属性（年齢、地域など）

**既存のロジスティック回帰モデルとの連携**:
- `st.session_state.model`: 学習済みモデル
- `st.session_state.train_result["coefficients"]`: 係数（価格弾力性を含む）

### 2.3 目的関数 (Objective Function)

ポートフォリオ全体の期待マージン（利益）を最大化：

$$
\text{Maximize: } \sum_i P(\text{conversion}_i) \times (P_i - C_i)
$$

- $P(\text{conversion}_i)$: 顧客 i の成約確率
- $P_i$: 顧客 i への提示価格
- $C_i$: 顧客 i のコスト（純保険料）

### 2.4 制約条件 (Constraints)

1. **係数の変動幅制約 (Local Constraints)**:

$$
r_j^{\text{lower}} \leq r_j \leq r_j^{\text{upper}}
$$

各レート係数は現行値の ±α% 以内に制限

2. **価格の変動幅制約 (Price Bounds)**:

$$
P_i^{\text{lower}} \leq P_i \leq P_i^{\text{upper}}
$$

個別価格は現行価格の ±β% 以内

3. **ボリューム目標制約 (Volume Target)**:

$$
\sum_i P(\text{conversion}_i) \geq V_{\text{target}}
$$

予想契約件数が目標を下回らない

## 3. 実装フェーズ

### Phase 1: モデル連携・弾力性可視化 (MVP)

**目的**: DBに保存されたロジスティック回帰モデルを読み込み、価格弾力性を可視化

**views/model_loader.py の機能**:
1. Supabase から学習済みモデルをロード
2. 係数（coefficients）から価格弾力性を抽出・表示
3. 弾力性の可視化（棒グラフ、感度分析チャート）

```python
# 弾力性の可視化例
def render_elasticity_visualization():
    """価格弾力性の可視化"""
    model = st.session_state.model
    coefficients = st.session_state.train_result["coefficients"]

    # 価格変数の係数 = 弾力性
    price_coef = coefficients.get("price", 0)

    # 価格変化に対する成約率変化をシミュレート
    price_range = np.linspace(0.8, 1.2, 50)  # 80% ~ 120%
    conversion_rates = predict_conversion(model, price_range)

    # Plotlyでチャート作成
    fig = px.line(x=price_range, y=conversion_rates,
                  labels={"x": "価格倍率", "y": "成約確率"})
```

### Phase 2: レートブック編集

**views/ratebook_editor.py の機能**:
1. レートブック（料率表）の作成・編集UI
2. 因子（年齢区分、地域など）の定義
3. 各因子のレート係数入力
4. インポート/エクスポート（CSV/Excel）

### Phase 3: 最適化実行

**lib/optimizer.py の機能**:
1. 目的関数の定義
2. 制約条件の設定
3. SciPy `minimize` による最適化実行
4. 結果の整形・保存

```python
from scipy.optimize import minimize, Bounds, LinearConstraint

def optimize_ratebook(
    current_rates: dict,
    demand_model,
    cost_data: pd.DataFrame,
    constraints: dict
) -> OptimizationResult:
    """レートブック最適化を実行"""

    def objective(rates):
        # 期待マージンの負値（最小化→最大化）
        prices = calculate_prices(rates, cost_data)
        conversions = demand_model.predict_proba(prices)
        margins = conversions * (prices - cost_data["pure_premium"])
        return -margins.sum()

    result = minimize(
        objective,
        x0=current_rates,
        method="SLSQP",
        bounds=constraints["rate_bounds"],
        constraints=constraints["volume_constraint"]
    )

    return OptimizationResult(result)
```

### Phase 4: 結果分析・レポート

**views/results_tab.py の機能**:
1. 最適化前後の比較
2. セグメント別の影響分析
3. 感度分析（What-If シミュレーション）
4. レポート出力

## 4. データベース設計

### 4.1 新規テーブル

```sql
-- レートブック
CREATE TABLE ratebooks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    version INTEGER DEFAULT 1,
    factors JSONB NOT NULL,  -- 因子定義
    rates JSONB NOT NULL,    -- レート係数
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 最適化履歴
CREATE TABLE optimization_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ratebook_id UUID REFERENCES ratebooks(id),
    model_id TEXT,  -- session_id からモデルを参照
    constraints JSONB,
    result JSONB,
    expected_margin NUMERIC,
    expected_volume NUMERIC,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

## 5. UI設計

### 5.1 ページ構成

```
📊 Ratebook Optimization
├── 📈 Model & Elasticity  ← Phase 1 (MVP)
│   ├── モデル選択/ロード
│   ├── 係数表示
│   └── 弾力性チャート
├── 📝 Ratebook Editor     ← Phase 2
│   ├── 因子定義
│   └── レート係数編集
├── ⚡ Optimizer           ← Phase 3
│   ├── 制約条件設定
│   └── 最適化実行
└── 📊 Results             ← Phase 4
    ├── 比較分析
    └── レポート出力
```

### 5.2 Phase 1 (MVP) UI詳細

```
┌─────────────────────────────────────────────────────────┐
│ 📈 Model & Elasticity                                   │
├─────────────────────────────────────────────────────────┤
│ ┌─────────────────┐ ┌─────────────────────────────────┐ │
│ │ Model Selection │ │ Coefficients                    │ │
│ │ ─────────────── │ │ ─────────────────────────────── │ │
│ │ [v] 現在のモデル │ │ 特徴量        係数              │ │
│ │ [ ] DB保存済み  │ │ ──────────    ─────             │ │
│ │                 │ │ price         -0.0234           │ │
│ │ Model Type:     │ │ age           0.0012            │ │
│ │ Logistic Reg    │ │ region_A      0.0523            │ │
│ │                 │ │ ...                             │ │
│ └─────────────────┘ └─────────────────────────────────┘ │
│                                                         │
│ ┌─────────────────────────────────────────────────────┐ │
│ │ Price Elasticity Analysis                           │ │
│ │                                                     │ │
│ │  100% ┤                                             │ │
│ │       │  ╲                                          │ │
│ │   80% ┤    ╲                                        │ │
│ │       │      ╲                                      │ │
│ │   60% ┤        ╲                                    │ │
│ │       │          ╲                                  │ │
│ │   40% ┤            ╲                                │ │
│ │       └────────────────────────────────             │ │
│ │        0.8    0.9    1.0    1.1    1.2              │ │
│ │                   Price Multiplier                  │ │
│ └─────────────────────────────────────────────────────┘ │
│                                                         │
│ ┌─────────────────────────────────────────────────────┐ │
│ │ Sensitivity Analysis                                │ │
│ │ ─────────────────                                   │ │
│ │ Price +10% → Conversion: -15.2%                     │ │
│ │ Price -10% → Conversion: +18.7%                     │ │
│ │                                                     │ │
│ │ Elasticity at current price: -1.52                  │ │
│ └─────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
```

## 6. 開発ロードマップ

### Sprint 1: MVP (Phase 1)
- [ ] `ratebook/` ディレクトリ構造作成
- [ ] `views/model_loader.py` 実装
- [ ] Streamlit ページ追加 (`pages/2_ratebook.py`)
- [ ] 弾力性可視化チャート実装

### Sprint 2: Ratebook Editor (Phase 2)
- [ ] レートブック編集UI
- [ ] DBテーブル作成（ratebooks）
- [ ] インポート/エクスポート機能

### Sprint 3: Optimizer (Phase 3)
- [ ] 最適化エンジン実装
- [ ] 制約条件UI
- [ ] 最適化実行・結果保存

### Sprint 4: Analysis & Reports (Phase 4)
- [ ] 比較分析ダッシュボード
- [ ] What-If シミュレーション
- [ ] レポート出力機能

## 7. 技術スタック

- **Frontend**: Streamlit
- **Optimization**: SciPy (minimize, SLSQP)
- **Visualization**: Plotly, Altair
- **Database**: Supabase (PostgreSQL)
- **ML Model**: scikit-learn (LogisticRegression)

## 8. 参考文献

- Larrard, A. de. "Commercial price optimization strategies in car insurance" - Section 4.2 Ratebook Optimization
- Boyd & Vandenberghe. "Convex Optimization" - Chapter 4 Convex Optimization Problems
