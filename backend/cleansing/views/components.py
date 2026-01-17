"""
共通UIコンポーネント
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from typing import Dict


def alert_badge(level: str, text: str):
    """アラートレベルに応じたバッジ表示"""
    colors = {
        "critical": "#ff4b4b",
        "warning": "#ffa500",
        "info": "#00cc00"
    }
    color = colors.get(level, "#808080")
    st.markdown(
        f'<span style="background-color:{color};color:white;padding:2px 8px;'
        f'border-radius:4px;font-size:0.9em;">{text}</span>',
        unsafe_allow_html=True
    )


def create_distribution_comparison_chart(
    ref_dist: Dict[str, float],
    cur_dist: Dict[str, float],
    column: str
) -> go.Figure:
    """基準/現在の分布比較グラフ"""
    all_labels = sorted(set(ref_dist.keys()) | set(cur_dist.keys()))

    ref_values = [ref_dist.get(l, 0) * 100 for l in all_labels]
    cur_values = [cur_dist.get(l, 0) * 100 for l in all_labels]

    fig = go.Figure()

    fig.add_trace(go.Bar(
        name='基準 (Reference)',
        x=all_labels,
        y=ref_values,
        marker_color='lightblue'
    ))

    fig.add_trace(go.Bar(
        name='現在 (Current)',
        x=all_labels,
        y=cur_values,
        marker_color='coral'
    ))

    fig.update_layout(
        title=f"{column} - 分布比較",
        xaxis_title="カテゴリ",
        yaxis_title="割合 (%)",
        barmode='group',
        height=300,
        margin=dict(l=40, r=40, t=40, b=40)
    )

    return fig


def create_column_stats(df: pd.DataFrame) -> pd.DataFrame:
    """列別統計情報のDataFrameを作成"""
    stats = []
    for col in df.columns:
        dtype = str(df[col].dtype)
        null_count = int(df[col].isnull().sum())
        null_pct = df[col].isnull().mean() * 100
        unique = int(df[col].nunique())

        stats.append({
            "列名": col,
            "型": dtype,
            "欠損数": null_count,
            "欠損率": f"{null_pct:.1f}%",
            "ユニーク": unique
        })

    return pd.DataFrame(stats)


def render_data_quality_metrics(df: pd.DataFrame):
    """データ品質メトリクスの表示"""
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("行数", f"{len(df):,}")

    with col2:
        st.metric("列数", len(df.columns))

    with col3:
        missing_cells = df.isnull().sum().sum()
        st.metric("欠損セル", f"{missing_cells:,}")

    with col4:
        missing_rate = df.isnull().mean().mean() * 100
        st.metric("欠損率", f"{missing_rate:.1f}%")


def render_recipe_step(step: dict, on_delete=None):
    """レシピステップの表示"""
    from ..lib import format_step_description

    step_id = step.get("id", "?")
    desc = format_step_description(step)

    col1, col2 = st.columns([9, 1])
    with col1:
        st.text(f"{step_id}. {desc}")
    with col2:
        if on_delete:
            if st.button("×", key=f"del_step_{step_id}"):
                on_delete(step_id)


def show_affected_preview(affected_count: int):
    """影響行数プレビュー"""
    if affected_count > 0:
        st.info(f"プレビュー: {affected_count:,}行が影響を受けます")
    else:
        st.warning("影響を受ける行がありません")
