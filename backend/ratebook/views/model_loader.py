"""
Model & Elasticity Tab - モデル状態確認と弾力性可視化

Model Learningページで学習したモデルの価格弾力性を可視化する。
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import sys
from pathlib import Path

# パス追加
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ratebook.lib import DemandModel


def render_model_elasticity_tab():
    """Model & Elasticity タブをレンダリング"""
    st.header("Model & Elasticity")
    st.caption("学習済みモデルの価格弾力性を分析")

    # モデル状態確認
    col1, col2 = st.columns([1, 2])

    with col1:
        _render_model_status()

    with col2:
        _render_coefficients_table()

    st.divider()

    # 弾力性分析セクション
    if _has_valid_model():
        _render_elasticity_analysis()
    else:
        st.info("👈 Model Learningページでロジスティック回帰モデルを学習してください")


def _render_model_status():
    """モデル状態を表示"""
    st.subheader("Model Status")

    if "model" in st.session_state and st.session_state.model is not None:
        model_type = st.session_state.get("model_type", "unknown")
        task_type = st.session_state.get("task_type", "unknown")
        train_result = st.session_state.get("train_result", {})

        if task_type == "classification":
            st.success("✅ 分類モデル利用可能")
        else:
            st.warning("⚠️ 回帰モデル（弾力性分析不可）")

        st.caption(f"Type: {model_type}")
        st.caption(f"Task: {task_type}")

        features = st.session_state.get("features_used", [])
        if features:
            st.caption(f"Features: {len(features)}")

        # 精度情報
        if train_result:
            accuracy = train_result.get("accuracy")
            auc = train_result.get("auc")
            if accuracy:
                st.metric("Accuracy", f"{accuracy:.1%}")
            if auc:
                st.metric("AUC", f"{auc:.3f}")
    else:
        st.warning("⚠️ モデルなし")
        st.caption("Model Learningページで学習してください")
        st.page_link("pages/0_model_learning.py", label="→ Model Learning", icon="🤖")


def _render_coefficients_table():
    """係数テーブルを表示"""
    st.subheader("Model Coefficients")

    if not _has_valid_model():
        st.caption("モデルを読み込むと係数が表示されます")
        return

    train_result = st.session_state.get("train_result", {})
    coefficients = train_result.get("coefficients", {})
    intercept = train_result.get("intercept", 0)

    if not coefficients:
        st.warning("係数情報がありません")
        return

    # 係数をDataFrameに変換
    coef_df = pd.DataFrame({
        "Feature": list(coefficients.keys()),
        "Coefficient": list(coefficients.values()),
    })
    coef_df["Abs_Coef"] = coef_df["Coefficient"].abs()
    coef_df = coef_df.sort_values("Abs_Coef", ascending=False)

    # 係数テーブル
    st.dataframe(
        coef_df[["Feature", "Coefficient"]],
        use_container_width=True,
        hide_index=True,
    )
    st.caption(f"Intercept: {intercept:.6f}")

    # 係数バーチャート
    fig = px.bar(
        coef_df,
        x="Coefficient",
        y="Feature",
        orientation="h",
        color="Coefficient",
        color_continuous_scale="RdBu_r",
        color_continuous_midpoint=0,
    )
    fig.update_layout(
        height=max(300, len(coef_df) * 30),
        showlegend=False,
        coloraxis_showscale=False,
    )
    st.plotly_chart(fig, use_container_width=True)


def _render_elasticity_analysis():
    """弾力性分析セクション"""
    st.subheader("Price Elasticity Analysis")

    # 価格変数の選択
    train_result = st.session_state.get("train_result", {})
    coefficients = train_result.get("coefficients", {})

    if not coefficients:
        st.warning("係数情報がありません")
        return

    col1, col2 = st.columns([1, 2])

    with col1:
        # 価格変数の選択
        st.markdown("**Price Variable**")
        price_var = st.selectbox(
            "価格を表す変数を選択",
            options=list(coefficients.keys()),
            key="rb_price_var",
            help="成約確率に影響を与える価格変数を選択",
        )

        if price_var:
            price_coef = coefficients[price_var]
            st.metric("Price Coefficient (β)", f"{price_coef:.6f}")

            # 弾力性の解釈
            if price_coef < 0:
                st.success("✅ 期待通り（価格↑ → 成約率↓）")
            else:
                st.warning("⚠️ 価格係数が正の値です")

    with col2:
        # 弾力性チャート
        if price_var and coefficients.get(price_var) is not None:
            _render_elasticity_chart(coefficients, price_var)

    st.divider()

    # 感度分析
    _render_sensitivity_analysis(coefficients, price_var)


def _render_elasticity_chart(coefficients: dict, price_var: str):
    """弾力性チャートを描画"""
    st.markdown("**Conversion Rate vs Price Multiplier**")

    train_result = st.session_state.get("train_result", {})
    intercept = train_result.get("intercept", 0)
    beta_price = coefficients.get(price_var, 0)

    # 価格倍率の範囲
    price_multipliers = np.linspace(0.7, 1.3, 61)

    # ベースのロジット値
    base_logit = intercept

    # シグモイド関数
    def sigmoid(x):
        return 1 / (1 + np.exp(-x))

    # 基準価格（倍率1.0）での成約率
    base_conversion = sigmoid(base_logit + beta_price * 1.0)

    # 各価格倍率での成約率をシミュレート
    conversion_rates = []
    for mult in price_multipliers:
        logit = base_logit + beta_price * mult
        conversion = sigmoid(logit)
        conversion_rates.append(conversion)

    # チャート作成
    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=price_multipliers,
        y=conversion_rates,
        mode="lines",
        name="Conversion Rate",
        line=dict(color="#3b82f6", width=2),
    ))

    # 基準点（1.0）にマーカー
    fig.add_trace(go.Scatter(
        x=[1.0],
        y=[base_conversion],
        mode="markers",
        name="Base Price",
        marker=dict(color="red", size=10),
    ))

    fig.update_layout(
        xaxis_title="Price Multiplier",
        yaxis_title="Conversion Rate",
        yaxis_tickformat=".1%",
        height=350,
        showlegend=True,
        legend=dict(yanchor="top", y=0.99, xanchor="right", x=0.99),
    )

    # 基準線
    fig.add_vline(x=1.0, line_dash="dash", line_color="gray", opacity=0.5)

    st.plotly_chart(fig, use_container_width=True)


def _render_sensitivity_analysis(coefficients: dict, price_var: str):
    """感度分析を表示"""
    st.subheader("Sensitivity Analysis")

    if not price_var or price_var not in coefficients:
        st.caption("価格変数を選択してください")
        return

    train_result = st.session_state.get("train_result", {})
    intercept = train_result.get("intercept", 0)
    beta_price = coefficients.get(price_var, 0)

    def sigmoid(x):
        return 1 / (1 + np.exp(-x))

    # 基準値
    base_logit = intercept + beta_price * 1.0
    base_conversion = sigmoid(base_logit)

    # 感度テーブル
    sensitivities = []
    for change in [-20, -10, -5, 0, 5, 10, 20]:
        mult = 1 + change / 100
        logit = intercept + beta_price * mult
        conversion = sigmoid(logit)
        conv_change = (conversion - base_conversion) / base_conversion * 100 if base_conversion > 0 else 0

        sensitivities.append({
            "Price Change": f"{change:+d}%",
            "Multiplier": f"{mult:.2f}",
            "Conversion Rate": f"{conversion:.1%}",
            "Conversion Change": f"{conv_change:+.1f}%",
        })

    sens_df = pd.DataFrame(sensitivities)

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**Sensitivity Table**")
        st.dataframe(sens_df, use_container_width=True, hide_index=True)

    with col2:
        st.markdown("**Key Insights**")

        # 弾力性の計算（近似）
        elasticity = beta_price * base_conversion * (1 - base_conversion)

        st.metric("Price Elasticity (approx)", f"{elasticity:.3f}")

        if abs(elasticity) > 1:
            st.info("弾力的（|ε| > 1）: 価格変化に敏感")
        else:
            st.info("非弾力的（|ε| < 1）: 価格変化に鈍感")

        if beta_price < 0:
            st.caption("💡 価格を上げると成約率は下がるが、マージンは改善する可能性があります")


def _has_valid_model() -> bool:
    """有効なモデルがあるかチェック"""
    if "model" not in st.session_state or st.session_state.model is None:
        return False
    if "train_result" not in st.session_state:
        return False
    task_type = st.session_state.get("task_type", "")
    return task_type == "classification"
