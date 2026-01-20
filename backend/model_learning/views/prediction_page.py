"""
予測ページ: 単一データの予測・可視化
"""
import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from sklearn.model_selection import train_test_split

from lib import save_session_to_supabase
from model_learning.lib import predict_single


def render_prediction_page():
    """予測ページをレンダリング"""
    st.header("予測")

    if st.session_state.model is None:
        st.warning("⚠️ モデル学習タブでモデルを学習してください")
        return

    model = st.session_state.model
    features_used = st.session_state.features_used
    task_type = st.session_state.get("task_type", "regression")
    binarize_threshold = st.session_state.get("binarize_threshold", None)

    # モデル情報の表示
    model_type = st.session_state.get("model_type", "linear_regression")
    available_models = st.session_state.available_models
    model_name = available_models.get(model_type, {}).get("name", model_type)
    st.info(f"🤖 使用モデル: **{model_name}**")

    # クラスラベルの取得
    cl = st.session_state.class_labels
    lbl_0 = cl.get("class_0", "クラス0")
    lbl_1 = cl.get("class_1", "クラス1")

    if task_type == "classification" and binarize_threshold is not None:
        st.caption(f"分類閾値: {binarize_threshold:.4f} ({lbl_0}: < 閾値, {lbl_1}: ≥ 閾値)")

    # 入力フォーム
    input_values = _render_input_form(features_used)

    # 予測実行
    _render_prediction_button(model, features_used, task_type, input_values, lbl_0, lbl_1, binarize_threshold)

    # 可視化
    if task_type == "regression" and "train_result" in st.session_state:
        _render_regression_visualization()
    elif task_type == "classification" and "train_result" in st.session_state:
        if model_type == "logistic_regression":
            _render_logistic_visualization(lbl_0, lbl_1)
        elif model_type == "lightgbm_classifier":
            _render_probability_distribution(lbl_0, lbl_1)


def _render_input_form(features_used: list) -> dict:
    """入力フォームをレンダリング"""
    st.subheader("特徴量の値を入力")

    input_values = {}
    cols = st.columns(min(len(features_used), 4))

    for i, feature in enumerate(features_used):
        col_idx = i % len(cols)
        with cols[col_idx]:
            df = st.session_state.df
            default_val = float(df[feature].mean())
            min_val = float(df[feature].min())
            max_val = float(df[feature].max())

            input_values[feature] = st.number_input(
                feature,
                min_value=min_val,
                max_value=max_val,
                value=default_val,
                format="%.4f"
            )

    return input_values


def _render_prediction_button(model, features_used, task_type, input_values, lbl_0, lbl_1, binarize_threshold):
    """予測ボタンと結果表示"""
    if "last_prediction" not in st.session_state:
        st.session_state.last_prediction = None

    if st.button("🔮 予測を実行", type="primary"):
        result = predict_single(model, input_values, features_used, task_type)
        st.session_state.last_prediction = result
        save_session_to_supabase()

        if task_type == "regression":
            prediction = result["value"]
            st.success(f"### 予測結果: **{prediction:.4f}**")

            if st.session_state.target_name == "PRICE":
                st.info(f"💰 推定住宅価格: ${prediction * 100000:,.0f}")
        else:
            prediction = result["value"]
            probability = result["probability"]

            class_label = lbl_1 if prediction == 1 else lbl_0
            st.success(f"### 予測結果: **{class_label}**")

            if probability is not None:
                prob_0, prob_1 = probability[0], probability[1]

                st.subheader("予測確率")
                col_p1, col_p2 = st.columns(2)
                with col_p1:
                    st.metric(lbl_0, f"{prob_0:.2%}")
                with col_p2:
                    st.metric(lbl_1, f"{prob_1:.2%}")

                fig = go.Figure(go.Bar(
                    x=[prob_0, prob_1],
                    y=[lbl_0, lbl_1],
                    orientation='h',
                    marker_color=["#ef4444", "#22c55e"],
                    text=[f"{prob_0:.2%}", f"{prob_1:.2%}"],
                    textposition="auto"
                ))
                fig.update_layout(
                    xaxis_title="確率",
                    height=200,
                    xaxis=dict(range=[0, 1])
                )
                st.plotly_chart(fig, use_container_width=True)

            if binarize_threshold is not None:
                st.caption(f"※ {lbl_1}: {st.session_state.target_name} ≥ {binarize_threshold:.4f}")


def _render_regression_visualization():
    """回帰モデルの可視化"""
    result = st.session_state.train_result

    st.markdown("---")
    st.subheader("📊 予測 vs 実測")

    plot_data_option = st.radio(
        "表示するデータ",
        ["両方", "訓練データのみ", "検証データのみ"],
        horizontal=True,
        key="pred_plot_data_option"
    )

    fig = go.Figure()

    if plot_data_option in ["両方", "訓練データのみ"]:
        fig.add_trace(go.Scatter(
            x=result["y_train"],
            y=result["y_train_pred"],
            mode="markers",
            name=f"訓練 (R²={result['train_r2']:.3f})",
            marker=dict(color="#3b82f6", opacity=0.5, size=5)
        ))

    if plot_data_option in ["両方", "検証データのみ"]:
        fig.add_trace(go.Scatter(
            x=result["y_test"],
            y=result["y_test_pred"],
            mode="markers",
            name=f"検証 (R²={result['test_r2']:.3f})",
            marker=dict(color="#22c55e", opacity=0.6, size=6)
        ))

    # 理想線
    all_y = np.concatenate([result["y_train"], result["y_test"]])
    min_val = all_y.min()
    max_val = all_y.max()
    fig.add_trace(go.Scatter(
        x=[min_val, max_val],
        y=[min_val, max_val],
        mode="lines",
        name="理想線 (予測=実測)",
        line=dict(dash="dash", color="red")
    ))

    # 予測結果をオーバーレイ
    if st.session_state.last_prediction is not None and st.session_state.last_prediction["type"] == "regression":
        pred_value = st.session_state.last_prediction["value"]
        fig.add_trace(go.Scatter(
            x=[pred_value],
            y=[pred_value],
            mode="markers",
            name=f"🔮 今回の予測: {pred_value:.4f}",
            marker=dict(
                color="#f59e0b",
                size=20,
                symbol="star",
                line=dict(color="white", width=2)
            )
        ))
        fig.add_hline(y=pred_value, line_dash="dot", line_color="#f59e0b", opacity=0.5)
        fig.add_vline(x=pred_value, line_dash="dot", line_color="#f59e0b", opacity=0.5)

    fig.update_layout(
        xaxis_title="実測値",
        yaxis_title="予測値",
        height=500,
        legend=dict(yanchor="top", y=0.99, xanchor="left", x=0.01)
    )
    st.plotly_chart(fig, use_container_width=True)

    if st.session_state.last_prediction is not None:
        st.caption("⭐ 黄色の星マークが今回の予測結果です。実測値が分かれば、その位置との比較ができます。")


def _render_logistic_visualization(lbl_0: str, lbl_1: str):
    """ロジスティック回帰の可視化"""
    result = st.session_state.train_result

    if result.get("y_test_pred_proba") is None:
        return

    st.markdown("---")
    st.subheader("📊 Logit vs 実際のクラス")
    st.caption("横軸: logit(P) = β₀ + β₁x₁ + ... （決定境界は logit=0）/ 縦軸: 実際のY値")

    prob_plot_option = st.radio(
        "表示するデータ",
        ["両方", "訓練データのみ", "検証データのみ"],
        horizontal=True,
        key="pred_prob_plot_option"
    )

    fig = go.Figure()

    def calc_logit(proba):
        proba_clipped = np.clip(proba, 1e-10, 1 - 1e-10)
        return np.log(proba_clipped / (1 - proba_clipped))

    # 訓練データ
    if prob_plot_option in ["両方", "訓練データのみ"]:
        model = st.session_state.model
        X_train_data = st.session_state.df[st.session_state.features_used].values
        y_orig = st.session_state.df[st.session_state.target_name].values
        if st.session_state.binarize_threshold is not None:
            y_binary = (y_orig >= st.session_state.binarize_threshold).astype(int)
        else:
            y_binary = y_orig

        X_tr, X_te, y_tr, y_te = train_test_split(
            X_train_data, y_binary,
            test_size=result["test_size"] / (result["train_size"] + result["test_size"]),
            random_state=42
        )
        y_train_proba = model.predict_proba(X_tr)[:, 1]
        y_train_logit = calc_logit(y_train_proba)

        jitter_train = np.random.uniform(-0.05, 0.05, len(y_tr))

        mask_0 = y_tr == 0
        fig.add_trace(go.Scatter(
            x=y_train_logit[mask_0],
            y=y_tr[mask_0] + jitter_train[mask_0],
            mode="markers",
            name=f"訓練・{lbl_0} (n={mask_0.sum()})",
            marker=dict(color="#3b82f6", opacity=0.5, size=5)
        ))
        mask_1 = y_tr == 1
        fig.add_trace(go.Scatter(
            x=y_train_logit[mask_1],
            y=y_tr[mask_1] + jitter_train[mask_1],
            mode="markers",
            name=f"訓練・{lbl_1} (n={mask_1.sum()})",
            marker=dict(color="#60a5fa", opacity=0.5, size=5)
        ))

    # 検証データ
    if prob_plot_option in ["両方", "検証データのみ"]:
        y_test = result["y_test"]
        y_test_proba = result["y_test_pred_proba"]
        y_test_logit = calc_logit(y_test_proba)

        jitter_test = np.random.uniform(-0.05, 0.05, len(y_test))

        mask_0 = y_test == 0
        fig.add_trace(go.Scatter(
            x=y_test_logit[mask_0],
            y=y_test[mask_0] + jitter_test[mask_0],
            mode="markers",
            name=f"検証・{lbl_0} (n={mask_0.sum()})",
            marker=dict(color="#ef4444", opacity=0.6, size=6)
        ))
        mask_1 = y_test == 1
        fig.add_trace(go.Scatter(
            x=y_test_logit[mask_1],
            y=y_test[mask_1] + jitter_test[mask_1],
            mode="markers",
            name=f"検証・{lbl_1} (n={mask_1.sum()})",
            marker=dict(color="#22c55e", opacity=0.6, size=6)
        ))

    # 決定境界
    fig.add_vline(x=0, line_dash="dash", line_color="gray", annotation_text="決定境界")

    # 予測結果をオーバーレイ
    if st.session_state.last_prediction is not None and st.session_state.last_prediction["type"] == "classification":
        pred_prob = st.session_state.last_prediction.get("probability")
        pred_class = st.session_state.last_prediction["value"]
        if pred_prob is not None:
            pred_logit = calc_logit(pred_prob[1])
            pred_label = lbl_1 if pred_class == 1 else lbl_0
            fig.add_trace(go.Scatter(
                x=[pred_logit],
                y=[pred_class],
                mode="markers",
                name=f"🔮 今回の予測: {pred_label} (logit={pred_logit:.2f})",
                marker=dict(
                    color="#f59e0b",
                    size=20,
                    symbol="star",
                    line=dict(color="white", width=2)
                )
            ))
            fig.add_vline(x=pred_logit, line_dash="dot", line_color="#f59e0b", opacity=0.7)

    fig.update_layout(
        xaxis_title="logit(P) = β₀ + Σβᵢxᵢ",
        yaxis_title="実際のY値",
        height=500,
        yaxis=dict(
            tickmode='array',
            tickvals=[0, 1],
            ticktext=[f'0 ({lbl_0})', f'1 ({lbl_1})'],
            range=[-0.2, 1.2]
        ),
        legend=dict(yanchor="top", y=0.99, xanchor="left", x=0.01)
    )
    st.plotly_chart(fig, use_container_width=True)

    if st.session_state.last_prediction is not None:
        st.caption("⭐ 黄色の星マークが今回の予測結果です。決定境界（logit=0）との位置関係を確認できます。")
    else:
        st.caption(f"💡 良いモデル: {lbl_0}は左側(logit<0)、{lbl_1}は右側(logit>0)に分離")

    # Logitヒストグラム
    _render_logit_histograms(result, lbl_0, lbl_1, prob_plot_option, calc_logit)


def _render_logit_histograms(result, lbl_0, lbl_1, prob_plot_option, calc_logit):
    """Logitヒストグラムを表示"""
    st.subheader("Logitのヒストグラム")
    hist_col1, hist_col2 = st.columns(2)

    with hist_col1:
        st.caption(f"**{lbl_0}（実際）のlogit分布**")
        fig_hist = go.Figure()
        if prob_plot_option in ["両方", "検証データのみ"]:
            mask_0 = result["y_test"] == 0
            logit_0 = calc_logit(result["y_test_pred_proba"][mask_0])
            fig_hist.add_trace(go.Histogram(
                x=logit_0,
                name="検証",
                marker_color="#ef4444",
                opacity=0.7
            ))
        if st.session_state.last_prediction is not None and st.session_state.last_prediction["type"] == "classification":
            pred_prob = st.session_state.last_prediction.get("probability")
            if pred_prob is not None:
                pred_logit = calc_logit(pred_prob[1])
                fig_hist.add_vline(x=pred_logit, line_dash="dot", line_color="#f59e0b", line_width=3,
                                  annotation_text="予測", annotation_position="top")
        fig_hist.add_vline(x=0, line_dash="dash", line_color="gray", annotation_text="決定境界")
        fig_hist.update_layout(xaxis_title="logit(P)", yaxis_title="件数", height=250)
        st.plotly_chart(fig_hist, use_container_width=True)

    with hist_col2:
        st.caption(f"**{lbl_1}（実際）のlogit分布**")
        fig_hist = go.Figure()
        if prob_plot_option in ["両方", "検証データのみ"]:
            mask_1 = result["y_test"] == 1
            logit_1 = calc_logit(result["y_test_pred_proba"][mask_1])
            fig_hist.add_trace(go.Histogram(
                x=logit_1,
                name="検証",
                marker_color="#22c55e",
                opacity=0.7
            ))
        if st.session_state.last_prediction is not None and st.session_state.last_prediction["type"] == "classification":
            pred_prob = st.session_state.last_prediction.get("probability")
            if pred_prob is not None:
                pred_logit = calc_logit(pred_prob[1])
                fig_hist.add_vline(x=pred_logit, line_dash="dot", line_color="#f59e0b", line_width=3,
                                  annotation_text="予測", annotation_position="top")
        fig_hist.add_vline(x=0, line_dash="dash", line_color="gray", annotation_text="決定境界")
        fig_hist.update_layout(xaxis_title="logit(P)", yaxis_title="件数", height=250)
        st.plotly_chart(fig_hist, use_container_width=True)

    st.caption(f"💡 {lbl_0}はlogit<0（左側）、{lbl_1}はlogit>0（右側）に分布するのが理想的")


def _render_probability_distribution(lbl_0: str, lbl_1: str):
    """LightGBM分類の確率分布を表示"""
    result = st.session_state.train_result

    if result.get("y_test_pred_proba") is None:
        return

    st.markdown("---")
    st.subheader("📊 予測確率の分布")
    st.caption("クラス1（陽性）の予測確率分布。決定境界は0.5")

    fig = go.Figure()

    y_test = result["y_test"]
    y_test_proba = result["y_test_pred_proba"]

    mask_0 = y_test == 0
    fig.add_trace(go.Histogram(
        x=y_test_proba[mask_0],
        name=f"実際: {lbl_0}",
        marker_color="#ef4444",
        opacity=0.6,
        nbinsx=30
    ))

    mask_1 = y_test == 1
    fig.add_trace(go.Histogram(
        x=y_test_proba[mask_1],
        name=f"実際: {lbl_1}",
        marker_color="#22c55e",
        opacity=0.6,
        nbinsx=30
    ))

    fig.add_vline(x=0.5, line_dash="dash", line_color="gray", annotation_text="決定境界 (0.5)")

    # 予測結果をオーバーレイ
    if st.session_state.last_prediction is not None and st.session_state.last_prediction["type"] == "classification":
        pred_prob = st.session_state.last_prediction.get("probability")
        if pred_prob is not None:
            pred_prob_1 = pred_prob[1]
            fig.add_vline(x=pred_prob_1, line_dash="dot", line_color="#f59e0b", line_width=3,
                         annotation_text=f"予測: {pred_prob_1:.2%}")

    fig.update_layout(
        xaxis_title=f"P({lbl_1})",
        yaxis_title="件数",
        height=400,
        barmode='overlay',
        xaxis=dict(range=[0, 1]),
        legend=dict(yanchor="top", y=0.99, xanchor="right", x=0.99)
    )
    st.plotly_chart(fig, use_container_width=True)

    st.caption(f"💡 良いモデル: {lbl_0}（赤）は左側(確率<0.5)、{lbl_1}（緑）は右側(確率>0.5)に分離")
