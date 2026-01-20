LarrardのRatebook Optimizationを検証・実装するための**合成データ（Synthetic Data）生成仕様書**を設計しました。

実際のデータが存在しない場合、あるいはアルゴリズムの動作検証（PoC）を行うためには、以下の構造を持つデータセットを生成する必要があります。特に重要なのは、**「価格弾力性（価格を変えたら需要がどう変わるか）」**と**「リスク（誰がデフォルトするか）」**の2つのシグナルがデータに埋め込まれていることです。

---

# 合成データ生成仕様書 (Loan Ratebook Optimization)

この設計では、主に3つのデータセットを定義します。

1. **申込・見積履歴データ (Applications & Quotes)**: 需要モデル（Take-up）の学習用
2. **パフォーマンスデータ (Performance)**: リスクモデル（PD/LGD）の学習用
3. **現行レートブック定義 (Current Ratebook)**: 最適化のベースライン

## 1. データ生成のロジック (Underlying Logic)

データをランダムに作るのではなく、以下の「正解（Ground Truth）」ルールに基づいて生成し、モデルがそれを再発見できるか検証します。

* **需要の正解ルール**:
* 金利が低いほど成約率は上がる（基本）。
* 「借入目的：借換（Refinance）」は金利に敏感（弾力性が高い）。
* 「借入目的：緊急医療（Medical）」は金利に鈍感（弾力性が低い）。
* 競合他社レートより低いと成約率が跳ね上がる。


* **リスクの正解ルール**:
* 信用スコアが低いほど、DTI（返済負担率）が高いほど、デフォルト率（PD）が上がる。



---

## 2. データセット詳細定義

### Dataset A: 申込・見積履歴 (historical_quotes.csv)

過去の顧客へのオファーと、その結果（成約したか否か）を記録したデータ。

| カラム名 | データ型 | 説明・生成ロジック |
| --- | --- | --- |
| `application_id` | String | 一意のID (例: APP-001) |
| `credit_score` | Integer | 信用スコア (例: 300-850)。正規分布またはベータ分布で生成。 |
| `annual_income` | Float | 年収。対数正規分布で生成。 |
| `dti_ratio` | Float | 返済負担率 (Debt-to-Income)。0.1〜0.6の一様分布。 |
| `loan_amount` | Float | 借入希望額。50万〜500万円。 |
| `loan_term` | Integer | 期間 (月数)。12, 24, 36, 48, 60 のカテゴリカル。 |
| `loan_purpose` | Category | 資金使途 (Debt Consolidation, Home Imp, Medical, etc.) |
| `competitor_rate` | Float | 競合の提示金利（推定）。市場金利 + ランダムノイズ。 |
| **`offered_rate`** | Float | **重要**: 顧客に提示された金利。<br>

<br>※モデル学習のために、基準金利に対して**ランダムなばらつき（実験的な値下げ/値上げ）**を含ませる必要があります。<br>

<br>`BaseRate(Score) + random.uniform(-0.02, +0.02)` |
| `market_rate_spread` | Float | `offered_rate - competitor_rate` (分析用) |
| **`is_taken`** | Binary | 成約フラグ (0/1)。ロジスティック関数 $P(\text{take-up}) = \sigma(\beta_0 + \beta_r \cdot r)$ に基づき、確率的に1を生成。※ここで $\beta_r$ (感応度) を `loan_purpose` ごとに変えて生成するのがコツ。 |

### Dataset B: パフォーマンスデータ (performance.csv)

成約した案件（Dataset Aで `is_taken=1` のもの）のその後の返済状況。

| カラム名 | データ型 | 説明・生成ロジック |
| --- | --- | --- |
| `application_id` | String | Dataset Aと結合するキー |
| `default_flag` | Binary | デフォルトフラグ (0/1)。<br>

<br>`credit_score` と `dti_ratio` に強く相関する確率で生成。 |
| `loss_amount` | Float | 損失額。デフォルト時のみ値が入る。<br>

<br>`loan_amount * (1 - RecoveryRate)`。 |
| `cost_of_funds` | Float | 資金調達コスト。成約時点の市場金利 (例: TIBOR/LIBOR + Spread)。 |
| `operation_cost` | Float | 1件あたりの変動費 (例: 10,000円)。 |

---

## 3. Pythonによる生成コード例 (Generator Design)

以下は、上記の仕様を具現化し、Larrardの手法を試すのに十分な複雑さを持ったデータを生成するPythonコードの構成案です。

```python
import pandas as pd
import numpy as np
from scipy.special import expit # シグモイド関数

def generate_synthetic_loan_data(n_samples=10000):
    np.random.seed(42)
    
    # --- 1. 顧客属性の生成 (X) ---
    data = pd.DataFrame({
        'application_id': [f'APP-{i:06d}' for i in range(n_samples)],
        'credit_score': np.random.normal(700, 50, n_samples).astype(int), # 平均700, 標準偏差50
        'annual_income': np.random.lognormal(15, 0.5, n_samples), # 対数正規分布
        'dti_ratio': np.random.beta(2, 5, n_samples),
        'loan_purpose': np.random.choice(['Consolidation', 'HomeImp', 'Medical', 'MajorPurchase'], n_samples),
        'loan_term': np.random.choice([36, 60], n_samples)
    })
    
    # クリップ処理（現実的な範囲に収める）
    data['credit_score'] = data['credit_score'].clip(300, 850)
    
    # --- 2. リスクの正解モデル (Ground Truth Risk) ---
    # スコアが低いほど、DTIが高いほどPDが高くなる
    # logit(PD) = Intercept - a*Score + b*DTI
    logit_pd = -0.01 * data['credit_score'] + 3 * data['dti_ratio'] + 2.0
    true_pd = expit(logit_pd)
    
    # 実際にデフォルトしたかどうかのフラグ生成
    data['default_flag'] = np.random.binomial(1, true_pd)
    
    # --- 3. 過去のプライシングポリシー (Historical Pricing) ---
    # 従来は単純な「スコア連動」だったと仮定
    # Score > 750 -> 5%, 700-750 -> 8%, <700 -> 12%
    base_rate = np.select(
        [data['credit_score'] > 750, data['credit_score'] > 700],
        [0.05, 0.08], 
        default=0.12
    )
    
    # ★重要: データに弾力性の学習余地を与えるため、ランダムなノイズ(営業担当の裁量など)を加える
    price_randomness = np.random.uniform(-0.015, 0.015, n_samples)
    data['offered_rate'] = base_rate + price_randomness
    data['offered_rate'] = data['offered_rate'].clip(0.01, 0.20) # 1%~20%に収める
    
    # --- 4. 需要の正解モデル (Ground Truth Demand) ---
    # 金利が低いほど成約しやすい。ただし「目的」によって感度が違う。
    
    # 基準感度
    sensitivity = -20.0 # 金利が1%上がるとlogitが0.2下がる的な係数
    
    # Medicalは金利に鈍感(係数を弱める), Consolidationは敏感(係数を強める)
    sensitivity_adj = data['loan_purpose'].map({
        'Medical': 0.5, 
        'Consolidation': 1.5,
        'HomeImp': 1.0,
        'MajorPurchase': 1.2
    })
    
    effective_sensitivity = sensitivity * sensitivity_adj
    
    # 競合レート（単純化のため、市場平均7%とする）との差分も効く
    market_rate = 0.07
    
    logit_takeup = 2.0 + (effective_sensitivity * (data['offered_rate'] - market_rate))
    true_takeup_prob = expit(logit_takeup)
    
    data['is_taken'] = np.random.binomial(1, true_takeup_prob)
    
    # --- 5. コスト情報の付加 ---
    data['cost_of_funds'] = 0.01 # 一律1%と仮定
    data['expected_loss_amt'] = data['loan_amount'] * true_pd * 0.6 # LGD=60%と仮定
    
    # 成約しなかったデータの事後情報はNullまたは計算対象外
    # (学習時は is_taken=1 のデータでPDモデルを作り、全データでDemandモデルを作る)
    
    return data

# データ生成実行
# df = generate_synthetic_loan_data()
# df.to_csv('synthetic_lending_data.csv')

```

## 4. このデータを使った検証ステップ

この合成データを使用すれば、設計書のフローをエンドツーエンドでテストできます。

1. **Phase 1 (Risk Modeling)**:
* `default_flag` を目的変数にしてPDモデルを学習させ、`true_pd` に近い予測値が出せるか確認する。


2. **Phase 2 (Demand Modeling)**:
* `is_taken` を目的変数、`offered_rate` を説明変数にしてロジスティック回帰を行う。
* `loan_purpose` ごとの弾力性の違い（Medicalは傾きが緩やか、など）が係数として正しく推定されるか確認する。


3. **Phase 3 (Optimization)**:
* 学習したPDモデルとDemandモデルを使い、Larrardの式で「最適な `offered_rate`」を算出する。
* **検証**: 最適化されたレートが、合成データのロジック（Medicalには高めの金利、Consolidationには低めの金利など）と合致する動きをするか確認する。



この仕様でデータを準備すれば、実際の顧客データを使う前のドライランとして最適です。