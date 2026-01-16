# LightGBM モデル追加 設計仕様書

## 概要

LightGBM（Light Gradient Boosting Machine）は、勾配ブースティング決定木アルゴリズムを使用した高性能な機械学習ライブラリです。回帰と分類の両方に対応したモデルを追加します。

### 追加するモデル

| モデルID | 名前 | タスクタイプ | 説明 |
|----------|------|-------------|------|
| `lightgbm_regressor` | LightGBM (回帰) | regression | 連続値予測用の勾配ブースティングモデル |
| `lightgbm_classifier` | LightGBM (分類) | classification | 二値分類用の勾配ブースティングモデル |

---

## 1. モデル学習ページ

### 1.1 モデル選択

**AVAILABLE_MODELS への追加:**

```python
AVAILABLE_MODELS = {
    "linear_regression": {...},
    "logistic_regression": {...},
    "lightgbm_regressor": {
        "name": "LightGBM (回帰)",
        "description": "勾配ブースティング決定木。高精度だが解釈性が低い。",
        "task_type": "regression",
        "has_equation": False  # 決定木のため数式表示なし
    },
    "lightgbm_classifier": {
        "name": "LightGBM (分類)",
        "description": "勾配ブースティング決定木。高精度な二値分類。",
        "task_type": "classification",
        "has_equation": False
    }
}
```

### 1.2 ハイパーパラメータ設定UI

LightGBM選択時に表示する専用の設定パネル。

```
┌─────────────────────────────────────────────────────────────┐
│ ⚙️ LightGBM ハイパーパラメータ                               │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  📊 基本設定                                                │
│  ┌─────────────────────┬─────────────────────┐             │
│  │ n_estimators        │ num_leaves          │             │
│  │ [━━━━━━○━━━] 100    │ [━━━○━━━━━━] 31     │             │
│  │ (木の数: 10-500)    │ (葉の数: 10-100)    │             │
│  └─────────────────────┴─────────────────────┘             │
│                                                             │
│  ┌─────────────────────┬─────────────────────┐             │
│  │ learning_rate       │ max_depth           │             │
│  │ [━━○━━━━━━━] 0.1    │ [━━━━━○━━━━] -1     │             │
│  │ (学習率: 0.01-0.3)  │ (深さ: -1=無制限)   │             │
│  └─────────────────────┴─────────────────────┘             │
│                                                             │
│  📐 正則化                                                  │
│  ┌─────────────────────┬─────────────────────┐             │
│  │ reg_alpha (L1)      │ reg_lambda (L2)     │             │
│  │ [○━━━━━━━━━] 0.0    │ [○━━━━━━━━━] 0.0    │             │
│  │ (0.0 - 10.0)        │ (0.0 - 10.0)        │             │
│  └─────────────────────┴─────────────────────┘             │
│                                                             │
│  📦 サンプリング                                            │
│  ┌─────────────────────┬─────────────────────┐             │
│  │ subsample           │ colsample_bytree    │             │
│  │ [━━━━━━━━━○] 1.0    │ [━━━━━━━━━○] 1.0    │             │
│  │ (行: 0.5-1.0)       │ (列: 0.5-1.0)       │             │
│  └─────────────────────┴─────────────────────┘             │
│                                                             │
│  ▼ 詳細設定（エキスパート向け）                             │
│    min_child_samples: 20                                    │
│    min_split_gain: 0.0                                      │
│    verbose: -1                                              │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

**パラメータ説明:**

| パラメータ | 説明 | デフォルト | 範囲 |
|-----------|------|-----------|------|
| `n_estimators` | 決定木の数 | 100 | 10 - 500 |
| `num_leaves` | 葉ノードの最大数 | 31 | 10 - 100 |
| `learning_rate` | 学習率 | 0.1 | 0.01 - 0.3 |
| `max_depth` | 木の最大深さ (-1=無制限) | -1 | -1, 3-20 |
| `reg_alpha` | L1正則化 | 0.0 | 0.0 - 10.0 |
| `reg_lambda` | L2正則化 | 0.0 | 0.0 - 10.0 |
| `subsample` | 各木で使用する行の割合 | 1.0 | 0.5 - 1.0 |
| `colsample_bytree` | 各木で使用する列の割合 | 1.0 | 0.5 - 1.0 |
| `min_child_samples` | 葉の最小サンプル数 | 20 | 5 - 100 |

### 1.3 学習結果表示

#### 1.3.1 評価指標（既存と同様）

**回帰の場合:**
```
┌─────────────────────────────────────────────────────────────┐
│ 📊 評価指標                                                 │
├────────────┬───────────────┬───────────────┐               │
│ 指標       │ 訓練データ    │ 検証データ    │               │
├────────────┼───────────────┼───────────────┤               │
│ R² Score   │ 0.9234        │ 0.8756        │               │
│ MSE        │ 0.0234        │ 0.0356        │               │
│ MAE        │ 0.1234        │ 0.1456        │               │
└────────────┴───────────────┴───────────────┘               │
│                                                             │
│ ⚠️ 過学習の可能性: 訓練R²と検証R²の差が 0.0478 あります    │
└─────────────────────────────────────────────────────────────┘
```

**分類の場合:**
```
┌─────────────────────────────────────────────────────────────┐
│ 📊 評価指標                                                 │
├────────────┬───────────────┬───────────────┐               │
│ 指標       │ 訓練データ    │ 検証データ    │               │
├────────────┼───────────────┼───────────────┤               │
│ Accuracy   │ 0.9500        │ 0.8900        │               │
│ Precision  │ 0.9400        │ 0.8800        │               │
│ Recall     │ 0.9600        │ 0.9000        │               │
│ F1 Score   │ 0.9499        │ 0.8899        │               │
│ ROC-AUC    │ 0.9800        │ 0.9400        │               │
└────────────┴───────────────┴───────────────┘               │
└─────────────────────────────────────────────────────────────┘
```

#### 1.3.2 特徴量重要度（LightGBM専用）

**数式の代わりに特徴量重要度を表示:**

```
┌─────────────────────────────────────────────────────────────┐
│ 📊 特徴量重要度 (Feature Importance)                        │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  MedInc      ████████████████████████████████████  0.423   │
│  AveRooms    ████████████████████                  0.198   │
│  Latitude    ██████████████████                    0.167   │
│  Longitude   ███████████████                       0.134   │
│  HouseAge    ██████████                            0.078   │
│                                                             │
│  ○ Split (分割回数)  ● Gain (情報利得)                      │
│                                                             │
│  ▼ 詳細データ                                               │
│  ┌──────────────┬──────────┬──────────┐                    │
│  │ Feature      │ Split    │ Gain     │                    │
│  ├──────────────┼──────────┼──────────┤                    │
│  │ MedInc       │ 1234     │ 0.4230   │                    │
│  │ AveRooms     │ 567      │ 0.1980   │                    │
│  │ ...          │ ...      │ ...      │                    │
│  └──────────────┴──────────┴──────────┘                    │
└─────────────────────────────────────────────────────────────┘
```

**重要度タイプの選択:**

| タイプ | 説明 |
|--------|------|
| `split` | 各特徴量が分割に使用された回数 |
| `gain` | 各特徴量による情報利得の合計 |

#### 1.3.3 使用ハイパーパラメータの表示

```
┌─────────────────────────────────────────────────────────────┐
│ 📋 使用したハイパーパラメータ                               │
├─────────────────────────────────────────────────────────────┤
│  n_estimators: 100    │  num_leaves: 31                    │
│  learning_rate: 0.1   │  max_depth: -1                     │
│  reg_alpha: 0.0       │  reg_lambda: 0.0                   │
│  subsample: 1.0       │  colsample_bytree: 1.0             │
└─────────────────────────────────────────────────────────────┘
│  📋 コピー用JSON                                            │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. 予測ページ

### 2.1 予測結果表示

既存モデルと同様の表示形式。

**回帰の場合:**
```
┌─────────────────────────────────────────────────────────────┐
│ 🔮 予測を実行                                               │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ### 予測結果: **2.3456**                                   │
│                                                             │
│  💰 推定住宅価格: $234,560                                  │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

**分類の場合:**
```
┌─────────────────────────────────────────────────────────────┐
│ 🔮 予測を実行                                               │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ### 予測結果: **高価格**                                   │
│                                                             │
│  予測確率                                                   │
│  ┌───────────────┬───────────────┐                         │
│  │ 低価格        │ 高価格        │                         │
│  │ 23.45%        │ 76.55%        │                         │
│  └───────────────┴───────────────┘                         │
│                                                             │
│  低価格 ████░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░ 23.45%          │
│  高価格 █████████████████████████████████ 76.55%           │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 予測 vs 実測グラフ

既存モデルと同様。回帰の場合は散布図、分類の場合は確率分布図。

### 2.3 SHAP値による予測説明（LightGBM専用・オプション）

個別予測の説明機能（将来拡張として検討）。

```
┌─────────────────────────────────────────────────────────────┐
│ 🔍 この予測の説明 (SHAP)                                    │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ベース値: 2.0687                                           │
│  予測値:   2.3456                                           │
│                                                             │
│  ← マイナス影響          プラス影響 →                       │
│                          │                                  │
│  MedInc (5.23)          ██████████████  +0.234             │
│  AveRooms (4.5)          ███████        +0.098             │
│  Latitude (37.5)   ████                 -0.056             │
│                                                             │
│  ※ SHAP値は各特徴量が予測値に与える影響を示します          │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 3. 技術実装詳細

### 3.1 依存パッケージ

**requirements.txt への追加:**
```
lightgbm>=4.0.0
```

### 3.2 インポート

```python
import lightgbm as lgb
from lightgbm import LGBMRegressor, LGBMClassifier
```

### 3.3 モデル作成ロジック

```python
# モデルの作成
if selected_model_type == "linear_regression":
    model = LinearRegression()
elif selected_model_type == "logistic_regression":
    model = LogisticRegression(max_iter=1000, random_state=42)
elif selected_model_type == "lightgbm_regressor":
    model = LGBMRegressor(
        n_estimators=n_estimators,
        num_leaves=num_leaves,
        learning_rate=learning_rate,
        max_depth=max_depth,
        reg_alpha=reg_alpha,
        reg_lambda=reg_lambda,
        subsample=subsample,
        colsample_bytree=colsample_bytree,
        min_child_samples=min_child_samples,
        random_state=42,
        verbose=-1
    )
elif selected_model_type == "lightgbm_classifier":
    model = LGBMClassifier(
        n_estimators=n_estimators,
        num_leaves=num_leaves,
        learning_rate=learning_rate,
        max_depth=max_depth,
        reg_alpha=reg_alpha,
        reg_lambda=reg_lambda,
        subsample=subsample,
        colsample_bytree=colsample_bytree,
        min_child_samples=min_child_samples,
        random_state=42,
        verbose=-1
    )
else:
    model = LinearRegression()
```

### 3.4 特徴量重要度の取得

```python
if hasattr(model, 'feature_importances_'):
    importance_df = pd.DataFrame({
        'feature': selected_features,
        'importance': model.feature_importances_
    }).sort_values('importance', ascending=False)

    # Plotlyで可視化
    fig = px.bar(
        importance_df,
        x='importance',
        y='feature',
        orientation='h',
        title='特徴量重要度'
    )
```

### 3.5 Session State への保存

```python
st.session_state.train_result = {
    "task_type": task_type,
    # 既存の評価指標...

    # LightGBM専用
    "feature_importances": dict(zip(selected_features, model.feature_importances_)) if hasattr(model, 'feature_importances_') else None,
    "hyperparameters": {
        "n_estimators": n_estimators,
        "num_leaves": num_leaves,
        "learning_rate": learning_rate,
        "max_depth": max_depth,
        "reg_alpha": reg_alpha,
        "reg_lambda": reg_lambda,
        "subsample": subsample,
        "colsample_bytree": colsample_bytree,
    } if selected_model_type.startswith("lightgbm") else None
}
```

---

## 4. UI/UXの考慮事項

### 4.1 ハイパーパラメータのデフォルト値

初心者にも使いやすいよう、LightGBMのデフォルト値を採用。

### 4.2 過学習警告

LightGBMは過学習しやすいため、訓練データと検証データの差が大きい場合に警告を表示。

```python
if task_type == "regression":
    if result['train_r2'] - result['test_r2'] > 0.1:
        st.warning("⚠️ 過学習の可能性があります。正則化パラメータの調整を検討してください。")
        st.info("💡 ヒント: reg_alpha, reg_lambda を増やす、または n_estimators を減らしてみてください。")
```

### 4.3 処理時間の表示

大きなデータセットでは学習に時間がかかるため、処理時間を表示。

```python
import time
start_time = time.time()
model.fit(X_train, y_train)
elapsed_time = time.time() - start_time
st.info(f"⏱️ 学習時間: {elapsed_time:.2f}秒")
```

---

## 5. 将来の拡張

### 5.1 Early Stopping

検証データでの性能が改善しなくなったら学習を停止。

```python
model.fit(
    X_train, y_train,
    eval_set=[(X_test, y_test)],
    callbacks=[lgb.early_stopping(stopping_rounds=10)]
)
```

### 5.2 クロスバリデーション

より安定した評価のためのクロスバリデーション機能。

### 5.3 ハイパーパラメータチューニング

Optuna等を使用した自動チューニング機能。

### 5.4 SHAP値による解釈

```python
import shap
explainer = shap.TreeExplainer(model)
shap_values = explainer.shap_values(X_input)
```

---

## 6. 実装チェックリスト

### Phase 1: 基本機能
- [ ] requirements.txtにlightgbm追加
- [ ] AVAILABLE_MODELSに2モデル追加
- [ ] ハイパーパラメータUI実装
- [ ] モデル学習ロジック実装
- [ ] 評価指標表示（既存流用）
- [ ] 特徴量重要度表示

### Phase 2: 予測機能
- [ ] 予測実行（既存ロジック流用可能）
- [ ] 予測 vs 実測グラフ（既存流用）
- [ ] 分類の場合の確率分布（既存流用）

### Phase 3: 拡張機能（オプション）
- [ ] Early Stopping対応
- [ ] 学習時間表示
- [ ] ハイパーパラメータのプリセット
- [ ] SHAP値表示

---

**作成日**: 2025-01-16
**バージョン**: 1.0
