# ローンRatebook最適化 変数定義表

本ドキュメントは、ローン審査・価格設定における数理モデルで使用する変数を定義します。
保険用語からローン用語へのマッピングも含みます。

---

## 1. 用語対応表（保険 → ローン）

| 保険用語 (Larrard) | ローン用語 | 記号 | 説明 |
|---|---|---|---|
| Premium (保険料) | Interest Rate (金利) | $r_i$ | 顧客 $i$ に提示する貸付金利（年率） |
| Base Premium | Base Rate (基準金利) | $r_{\text{base}}$ | 市場金利やタリフの基準値 |
| Actuarial Cost | Hurdle Rate (損益分岐金利) | $C_i$ | 資金調達コスト + 予想損失 + 経費 |
| Conversion Rate | Take-up Rate (成約率) | $P(\text{take-up}_i)$ | 提示金利で顧客が借入に同意する確率 |
| Price Elasticity | Rate Sensitivity (金利感応度) | $\beta_r$ | 金利変化に対する成約率の感応度 |
| Claim Risk | Default Risk (デフォルトリスク) | $\text{PD}_i$ | 顧客が返済不能になる確率 |
| Loss Ratio | LGD (デフォルト時損失率) | $\text{LGD}$ | デフォルト時の損失割合 |
| Ratebook | Rate Sheet / Pricing Grid | $\boldsymbol{\rho}$ | 属性ごとの適用金利係数表 |

---

## 2. 主要変数一覧

### 2.1 決定変数（最適化対象）

| 記号 | 名称 | 定義 | 単位/範囲 |
|---|---|---|---|
| $\rho_j$ | レートブック係数 | 属性 $j$ に対する乗率 | $(0.8, 1.2)$ 等 |
| $\boldsymbol{\rho}$ | 係数ベクトル | $(\rho_1, \rho_2, \ldots, \rho_k)$ | - |
| $\theta_j$ | 対数係数 | $\theta_j = \log(\rho_j)$ | $\mathbb{R}$ |

### 2.2 顧客属性変数

| 記号 | 名称 | 定義 | 例 |
|---|---|---|---|
| $i$ | 顧客インデックス | $i \in \{1, \ldots, n\}$ | - |
| $j$ | 属性インデックス | $j \in \{1, \ldots, k\}$ | 信用ランク、期間等 |
| $x_{ij}$ | ダミー変数 | 顧客 $i$ が属性 $j$ に該当すれば 1、それ以外 0 | - |
| $X_i$ | 特徴量ベクトル | 顧客 $i$ の全属性 | 年収、DTI、スコア等 |
| $L_i$ | 融資金額 | 顧客 $i$ の借入希望額 | 円 |

### 2.3 価格関連変数

| 記号 | 名称 | 定義 | 単位 |
|---|---|---|---|
| $r_i$ | 提示金利 | 顧客 $i$ への最適化後の金利 | % (年率) |
| $r_i^{\text{ref}}$ | 参照金利 | 現行の提示金利または基準価格 | % |
| $r_{\text{base}}$ | 基準金利 | 市場金利やベースレート | % |
| $r_{\max}$ | 上限金利 | 法定上限（利息制限法等） | 15-20% |

### 2.4 コスト関連変数

| 記号 | 名称 | 定義 | 説明 |
|---|---|---|---|
| $C_i$ | 損益分岐金利 | $C_i = \text{CoF} + \text{EL}_i + \epsilon$ | Hurdle Rate |
| $\text{CoF}$ | 資金調達コスト | Cost of Funds | 市場金利、TIBOR等 |
| $\text{EL}_i$ | 予想損失率 | $\text{EL}_i = \text{PD}_i \times \text{LGD}$ | Expected Loss |
| $\text{PD}_i$ | デフォルト確率 | Probability of Default | リスクモデルで予測 |
| $\text{LGD}$ | デフォルト時損失率 | Loss Given Default | 通常 40-60% |
| $\epsilon$ | 経費率 | オペレーションコスト | 固定費等 |

### 2.5 需要モデル変数

| 記号 | 名称 | 定義 | 説明 |
|---|---|---|---|
| $P(\text{take-up}_i)$ | 成約確率 | 金利 $r_i$ での成約確率 | ロジスティック回帰で予測 |
| $\sigma(\cdot)$ | シグモイド関数 | $\sigma(z) = \frac{1}{1+e^{-z}}$ | - |
| $\beta_0$ | 切片 | ベースの成約傾向 | - |
| $\beta_r$ | 金利係数 | 金利感応度（通常負の値） | - |
| $\beta_k$ | 属性係数 | 属性 $k$ の影響度 | - |

### 2.6 目的関数・制約関連

| 記号 | 名称 | 定義 | 説明 |
|---|---|---|---|
| $\text{Margin}_i$ | マージン | $r_i - C_i$ | 1顧客あたりの利ざや |
| $\gamma$ | ボリューム目標 | 目標成約率（CVR） | 制約条件 |
| $\text{Budget}$ | リスク予算 | 許容総損失額 | 制約条件 |

---

## 3. 数式早見表

### 3.1 価格決定式

**乗法形式:**

$$
r_i(\boldsymbol{\rho}) = r_i^{\text{ref}} \times \prod_{j=1}^{k} \rho_j^{x_{ij}}
$$

**対数線形形式（推奨）:**

$$
\log(r_i) = \log(r_{\text{base}}) + \sum_{j=1}^{k} x_{ij} \cdot \theta_j
$$

### 3.2 需要モデル

$$
P(\text{take-up}_i \mid r_i) = \sigma\left(\beta_0 + \beta_r \cdot r_i + \sum_{k} \beta_k X_{ik}\right)
$$

### 3.3 目的関数

$$
\max_{\boldsymbol{\rho}} \sum_{i=1}^{n} P(\text{take-up}_i) \times L_i \times (r_i(\boldsymbol{\rho}) - C_i)
$$

### 3.4 制約条件

**金利上限制約（利息制限法）:**

$$
r_i \leq r_{\max}
$$

**ボリューム目標制約:**

$$
\frac{1}{n} \sum_{i=1}^{n} P(\text{take-up}_i) \geq \gamma
$$

**リスク総量制約:**

$$
\sum_{i=1}^{n} P(\text{take-up}_i) \times L_i \times \text{EL}_i \leq \text{Budget}
$$

---

## 4. 実装時の注意事項

### 4.1 数値安定性

- 乗率 $\rho_j$ は直接最適化せず、対数 $\theta_j = \log(\rho_j)$ を最適化変数とする
- これにより乗算が加算になり、勾配計算が安定する

### 4.2 基準カテゴリの固定

- 各属性群（例：信用ランク）につき、1つの水準を基準として $\theta = 0$（$\rho = 1$）に固定
- 多重共線性を回避し、解釈性を向上

### 4.3 単位の統一

- 金利は全て年率（%）で統一
- 金額は円単位で統一
- 確率は 0-1 の範囲

---

## 5. 参照

- [コンセプト](0_concept.md): ビジネス背景と用語マッピング
- [数式](3_equation.md): 実装用の詳細な数式
- [API設計](6_api_design.md): システム実装仕様
