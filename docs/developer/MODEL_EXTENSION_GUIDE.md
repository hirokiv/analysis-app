# モデル拡張ガイド

このドキュメントでは、新しい機械学習モデルをアプリケーションに追加する方法を説明します。

## 目次

1. [現在のモデル構造](#1-現在のモデル構造)
2. [新しいモデルの追加手順](#2-新しいモデルの追加手順)
3. [実装例: Ridge回帰](#3-実装例-ridge回帰)
4. [実装例: LightGBM](#4-実装例-lightgbm)
5. [ハイパーパラメータの追加](#5-ハイパーパラメータの追加)
6. [モデル固有の可視化](#6-モデル固有の可視化)

---

## 1. 現在のモデル構造

### 1.1 AVAILABLE_MODELS 定義

```python
AVAILABLE_MODELS = {
    "linear_regression": {
        "name": "線形回帰 (Linear Regression)",
        "description": "基本的な線形回帰モデル。解釈性が高い。",
        "has_equation": True
    },
    # 将来追加予定のモデル...
}
```

### 1.2 モデル定義の属性

| 属性 | 型 | 説明 |
|------|-----|------|
| `name` | str | UI に表示する名前 |
| `description` | str | モデルの説明 |
| `has_equation` | bool | 数式表示が可能か（線形モデルは True） |

### 1.3 学習処理の流れ

```python
# 1. モデルの選択
selected_model_type = model_options[selected_model_idx]

# 2. モデルの作成
if selected_model_type == "linear_regression":
    model = LinearRegression()

# 3. 学習
model.fit(X_train, y_train)

# 4. 結果の保存
st.session_state.model = model
st.session_state.model_type = selected_model_type
st.session_state.train_result = {
    "coefficients": dict(zip(features, model.coef_)) if hasattr(model, 'coef_') else None,
    "intercept": model.intercept_ if hasattr(model, 'intercept_') else None,
    ...
}
```

---

## 2. 新しいモデルの追加手順

### Step 1: 依存関係の追加

```bash
# requirements.txt に追加
uv pip install lightgbm  # 例: LightGBM の場合
```

### Step 2: AVAILABLE_MODELS に定義を追加

```python
AVAILABLE_MODELS = {
    "linear_regression": {...},

    # 新しいモデルを追加
    "new_model": {
        "name": "新しいモデル名",
        "description": "モデルの説明",
        "has_equation": False,  # 数式表示可能なら True
    },
}
```

### Step 3: モデル作成ロジックを追加

```python
# モデルの作成（将来の拡張ポイント）
if selected_model_type == "linear_regression":
    model = LinearRegression()
elif selected_model_type == "new_model":
    from some_library import NewModel
    model = NewModel()
else:
    model = LinearRegression()
```

### Step 4: 結果表示のカスタマイズ（オプション）

モデル固有の情報（特徴量重要度など）を表示する場合は、結果表示部分を拡張します。

---

## 3. 実装例: Ridge回帰

### 3.1 AVAILABLE_MODELS への追加

```python
AVAILABLE_MODELS = {
    "linear_regression": {
        "name": "線形回帰 (Linear Regression)",
        "description": "基本的な線形回帰モデル。解釈性が高い。",
        "has_equation": True
    },
    "ridge": {
        "name": "Ridge回帰 (Ridge Regression)",
        "description": "L2正則化付き線形回帰。過学習を抑制。",
        "has_equation": True
    },
}
```

### 3.2 モデル作成ロジック

```python
if selected_model_type == "linear_regression":
    model = LinearRegression()
elif selected_model_type == "ridge":
    from sklearn.linear_model import Ridge
    model = Ridge(alpha=1.0)  # alpha はハイパーパラメータ
```

### 3.3 ハイパーパラメータ UI（オプション）

```python
if selected_model_type == "ridge":
    alpha = st.slider("正則化強度 (alpha)", 0.01, 10.0, 1.0, 0.1)
    model = Ridge(alpha=alpha)
```

---

## 4. 実装例: LightGBM

### 4.1 依存関係のインストール

```bash
uv pip install lightgbm
```

### 4.2 AVAILABLE_MODELS への追加

```python
AVAILABLE_MODELS = {
    # 既存のモデル...

    "lightgbm": {
        "name": "LightGBM",
        "description": "勾配ブースティング決定木。高精度だが解釈性は低い。",
        "has_equation": False  # 数式表示不可
    },
}
```

### 4.3 モデル作成ロジック

```python
elif selected_model_type == "lightgbm":
    import lightgbm as lgb
    model = lgb.LGBMRegressor(
        n_estimators=100,
        learning_rate=0.1,
        max_depth=6,
        random_state=42
    )
```

### 4.4 結果保存の修正

LightGBM は `coef_` を持たないため、条件分岐が必要：

```python
st.session_state.train_result = {
    "r2": r2_score(y_test, y_pred),
    "mse": mean_squared_error(y_test, y_pred),
    "mae": mean_absolute_error(y_test, y_pred),
    # 線形モデルの場合のみ係数を保存
    "coefficients": dict(zip(selected_features, model.coef_)) if hasattr(model, 'coef_') else None,
    "intercept": model.intercept_ if hasattr(model, 'intercept_') else None,
    # LightGBM の場合は特徴量重要度を保存
    "feature_importance": dict(zip(selected_features, model.feature_importances_)) if hasattr(model, 'feature_importances_') else None,
    ...
}
```

### 4.5 特徴量重要度の表示

```python
# 結果表示部分に追加
if result.get("feature_importance"):
    st.subheader("特徴量重要度")
    importance_df = pd.DataFrame({
        "特徴量": list(result["feature_importance"].keys()),
        "重要度": list(result["feature_importance"].values())
    })
    importance_df = importance_df.sort_values("重要度", ascending=False)

    fig = px.bar(importance_df, x="特徴量", y="重要度")
    st.plotly_chart(fig, use_container_width=True)
```

---

## 5. ハイパーパラメータの追加

### 5.1 AVAILABLE_MODELS の拡張

```python
AVAILABLE_MODELS = {
    "lightgbm": {
        "name": "LightGBM",
        "description": "勾配ブースティング決定木",
        "has_equation": False,
        "hyperparameters": {
            "n_estimators": {
                "type": "int",
                "default": 100,
                "min": 10,
                "max": 500,
                "step": 10,
                "description": "決定木の数"
            },
            "learning_rate": {
                "type": "float",
                "default": 0.1,
                "min": 0.01,
                "max": 1.0,
                "step": 0.01,
                "description": "学習率"
            },
            "max_depth": {
                "type": "int",
                "default": 6,
                "min": 1,
                "max": 20,
                "step": 1,
                "description": "木の最大深さ"
            }
        }
    },
}
```

### 5.2 動的なハイパーパラメータ UI

```python
# モデル選択後にハイパーパラメータ UI を表示
model_config = AVAILABLE_MODELS[selected_model_type]
hyperparams = {}

if "hyperparameters" in model_config:
    st.subheader("ハイパーパラメータ")

    for param_name, param_config in model_config["hyperparameters"].items():
        if param_config["type"] == "int":
            hyperparams[param_name] = st.slider(
                param_config["description"],
                param_config["min"],
                param_config["max"],
                param_config["default"],
                param_config["step"],
                key=f"hp_{param_name}"
            )
        elif param_config["type"] == "float":
            hyperparams[param_name] = st.slider(
                param_config["description"],
                param_config["min"],
                param_config["max"],
                param_config["default"],
                param_config["step"],
                key=f"hp_{param_name}"
            )

# モデル作成時にハイパーパラメータを使用
if selected_model_type == "lightgbm":
    import lightgbm as lgb
    model = lgb.LGBMRegressor(**hyperparams, random_state=42)
```

---

## 6. モデル固有の可視化

### 6.1 決定木の可視化（LightGBM）

```python
if selected_model_type == "lightgbm" and st.checkbox("決定木を表示"):
    import lightgbm as lgb
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(20, 10))
    lgb.plot_tree(model, tree_index=0, ax=ax)
    st.pyplot(fig)
```

### 6.2 学習曲線の表示

```python
# 学習時にコールバックでログを取得
if selected_model_type == "lightgbm":
    evals_result = {}
    model.fit(
        X_train, y_train,
        eval_set=[(X_test, y_test)],
        eval_metric='rmse',
        callbacks=[lgb.record_evaluation(evals_result)]
    )

    # 学習曲線の表示
    fig = px.line(
        x=range(len(evals_result['valid_0']['rmse'])),
        y=evals_result['valid_0']['rmse'],
        labels={'x': 'Iteration', 'y': 'RMSE'}
    )
    st.plotly_chart(fig)
```

---

## チェックリスト

新しいモデルを追加する際のチェックリスト：

- [ ] `requirements.txt` に依存関係を追加
- [ ] `AVAILABLE_MODELS` に定義を追加
- [ ] モデル作成ロジックを追加
- [ ] `has_equation` の設定（線形モデルは True）
- [ ] 結果保存の処理を確認（`coef_`, `intercept_`, `feature_importances_`）
- [ ] 必要に応じて特徴量重要度の表示を追加
- [ ] ハイパーパラメータ UI の追加（オプション）
- [ ] ドキュメントの更新

---

## 関連ドキュメント

- [設計仕様書](../prototyping/DESIGN_SPEC.md)
- [開発者ガイド](./DEVELOPER_GUIDE.md)
- [データ処理ガイド](./DATA_PROCESSING.md)

---

**更新日**: 2025-01-16
