"""
可視化ページ: 散布図・相関行列・ペアプロット
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def render_viz_page():
    """可視化ページをレンダリング"""
    st.header("可視化")

    if st.session_state.df is None:
        st.warning("⚠️ データタブでデータを読み込んでください")
        return

    df = st.session_state.df
    df_original = st.session_state.df_original
    target = st.session_state.target_name
    features = [col for col in df.columns if col != target]

    # Truncate状態の表示
    if len(df) != len(df_original):
        st.success(f"✅ **Truncate後のデータを使用中**: {len(df)}行 (元: {len(df_original)}行)")
    else:
        st.info(f"📊 データ: {len(df)}行 (Truncateなし)")

    col1, col2 = st.columns(2)

    with col1:
        _render_scatter_plot(df, features, target)

    with col2:
        _render_correlation_bar(df, features, target)

    _render_correlation_heatmap(df)
    _render_pairplot(df)


def _render_scatter_plot(df: pd.DataFrame, features: list, target: str):
    """散布図をレンダリング"""
    st.subheader("散布図")
    selected_feature = st.selectbox("特徴量を選択", features)

    fig = px.scatter(
        df.sample(min(1000, len(df))),
        x=selected_feature,
        y=target,
        opacity=0.6,
        title=f"{selected_feature} vs {target}"
    )
    fig.update_layout(height=400)
    st.plotly_chart(fig, use_container_width=True)


def _render_correlation_bar(df: pd.DataFrame, features: list, target: str):
    """相関係数のバーチャートをレンダリング"""
    st.subheader("相関係数")
    correlations = df[features].corrwith(df[target]).sort_values(ascending=True)

    fig = go.Figure(go.Bar(
        x=correlations.values,
        y=correlations.index,
        orientation='h',
        marker_color=['#ef4444' if v < 0 else '#22c55e' for v in correlations.values]
    ))
    fig.update_layout(
        title=f"{target}との相関係数",
        xaxis_title="相関係数",
        height=400
    )
    st.plotly_chart(fig, use_container_width=True)


def _render_correlation_heatmap(df: pd.DataFrame):
    """相関行列ヒートマップをレンダリング"""
    st.subheader("相関行列ヒートマップ")
    corr_matrix = df.corr()
    fig = px.imshow(
        corr_matrix,
        text_auto=".2f",
        color_continuous_scale="RdBu_r",
        aspect="auto"
    )
    fig.update_layout(height=500)
    st.plotly_chart(fig, use_container_width=True)


def _render_pairplot(df: pd.DataFrame):
    """散布図行列（ペアプロット）をレンダリング"""
    st.subheader("散布図行列（ペアプロット）")
    st.caption("対角: 各変数のヒストグラム / 非対角: 変数間の散布図")

    all_cols = df.columns.tolist()
    default_cols = all_cols[:5] if len(all_cols) > 5 else all_cols
    pairplot_cols = st.multiselect(
        "表示する変数を選択（最大6つ推奨）",
        all_cols,
        default=default_cols,
        key="pairplot_columns"
    )

    if len(pairplot_cols) >= 2:
        n_vars = len(pairplot_cols)

        df_sample = df[pairplot_cols].sample(min(500, len(df)), random_state=42)

        fig = make_subplots(
            rows=n_vars,
            cols=n_vars,
            horizontal_spacing=0.02,
            vertical_spacing=0.02
        )

        for i, col_y in enumerate(pairplot_cols):
            for j, col_x in enumerate(pairplot_cols):
                row = i + 1
                col = j + 1

                if i == j:
                    # 対角成分: ヒストグラム
                    fig.add_trace(
                        go.Histogram(
                            x=df_sample[col_x],
                            marker_color="#3b82f6",
                            opacity=0.7,
                            showlegend=False
                        ),
                        row=row, col=col
                    )
                else:
                    # 非対角成分: 散布図
                    corr_val = df[col_x].corr(df[col_y])
                    if corr_val > 0.5:
                        color = "#22c55e"
                    elif corr_val < -0.5:
                        color = "#ef4444"
                    else:
                        color = "#6b7280"

                    fig.add_trace(
                        go.Scatter(
                            x=df_sample[col_x],
                            y=df_sample[col_y],
                            mode="markers",
                            marker=dict(size=3, color=color, opacity=0.5),
                            showlegend=False
                        ),
                        row=row, col=col
                    )

                # 軸ラベル
                if i == n_vars - 1:
                    fig.update_xaxes(title_text=col_x, row=row, col=col, title_font_size=10)
                else:
                    fig.update_xaxes(showticklabels=False, row=row, col=col)

                if j == 0:
                    fig.update_yaxes(title_text=col_y, row=row, col=col, title_font_size=10)
                else:
                    fig.update_yaxes(showticklabels=False, row=row, col=col)

        fig.update_layout(
            height=150 * n_vars,
            title_text="散布図行列",
            showlegend=False
        )
        st.plotly_chart(fig, use_container_width=True)

        st.caption("🟢 緑: 正の強い相関 (r > 0.5) | 🔴 赤: 負の強い相関 (r < -0.5) | ⚪ グレー: 弱い相関")
    elif len(pairplot_cols) == 1:
        st.warning("2つ以上の変数を選択してください")
    else:
        st.info("変数を選択すると散布図行列が表示されます")
