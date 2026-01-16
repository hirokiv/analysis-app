# モデル仕様書

このディレクトリには、アプリケーションで使用可能な各機械学習モデルの仕様書が含まれています。

## 利用可能なモデル

### 回帰モデル (Regression)

| モデル | 説明 | ドキュメント |
|--------|------|--------------|
| 線形回帰 | 基本的な線形回帰。解釈性が高い | [LINEAR_REGRESSION.md](./LINEAR_REGRESSION.md) |
| LightGBM (回帰) | 勾配ブースティング決定木。高精度 | [LIGHTGBM.md](./LIGHTGBM.md) |

### 分類モデル (Classification)

| モデル | 説明 | ドキュメント |
|--------|------|--------------|
| ロジスティック回帰 | 二値分類。確率を出力。解釈性が高い | [LOGISTIC_REGRESSION.md](./LOGISTIC_REGRESSION.md) |
| LightGBM (分類) | 勾配ブースティング決定木。高精度 | [LIGHTGBM.md](./LIGHTGBM.md) |

## モデル比較

| 特性 | 線形回帰 | ロジスティック回帰 | LightGBM |
|------|----------|-------------------|----------|
| タスク | 回帰 | 分類 | 回帰/分類 |
| 解釈性 | ◎ 高い | ◎ 高い | △ 低い |
| 非線形対応 | ✕ | ✕ | ◎ |
| 計算速度 | ◎ 高速 | ◎ 高速 | ○ 中程度 |
| 過学習リスク | 低い | 低い | 高い |
| ハイパラ調整 | 不要 | 最小限 | 必要 |
| 数式表示 | ○ | ○ | ✕ |
| 特徴量重要度 | △ 係数 | △ 係数 | ◎ |

## 共通仕様

### 評価指標

**回帰モデル:**
- R² Score（決定係数）
- MSE（平均二乗誤差）
- MAE（平均絶対誤差）

**分類モデル:**
- Accuracy（正解率）
- Precision（適合率）
- Recall（再現率）
- F1 Score
- ROC-AUC

### Session State 共通構造

```python
st.session_state.model           # 学習済みモデル
st.session_state.model_type      # モデルタイプID
st.session_state.task_type       # "regression" or "classification"
st.session_state.features_used   # 使用した特徴量リスト
st.session_state.train_result    # 学習結果（モデルにより構造が異なる）
```

## 実装ステータス

| モデル | ステータス |
|--------|-----------|
| 線形回帰 | ✅ 実装済み |
| ロジスティック回帰 | ✅ 実装済み |
| LightGBM (回帰) | 📝 設計済み |
| LightGBM (分類) | 📝 設計済み |

---

**更新日**: 2025-01-16
