"""
可視化関数
"""
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def create_scatter_plot(df: pd.DataFrame, x: str, y: str, title: str = None, sample_size: int = 1000):
    """散布図を作成"""
    sample_df = df.sample(min(sample_size, len(df)))
    fig = px.scatter(sample_df, x=x, y=y, title=title, opacity=0.6)
    return fig


def create_correlation_heatmap(df: pd.DataFrame, columns: list = None):
    """相関係数ヒートマップを作成"""
    if columns:
        corr_matrix = df[columns].corr()
    else:
        corr_matrix = df.corr()

    fig = px.imshow(
        corr_matrix,
        text_auto=".2f",
        aspect="auto",
        color_continuous_scale="RdBu_r",
        zmin=-1, zmax=1
    )
    fig.update_layout(title="相関係数ヒートマップ")
    return fig


def create_pairplot(df: pd.DataFrame, columns: list, sample_size: int = 500):
    """ペアプロットを作成"""
    sample_df = df[columns].sample(min(sample_size, len(df)))
    fig = px.scatter_matrix(
        sample_df,
        dimensions=columns,
        opacity=0.5
    )
    fig.update_traces(diagonal_visible=True, showupperhalf=False)
    fig.update_layout(height=800)
    return fig


def create_histogram_comparison(df_original: pd.DataFrame, df_truncated: pd.DataFrame,
                                column: str, lower_val: float = None, upper_val: float = None):
    """Truncate前後のヒストグラム比較"""
    fig = make_subplots(rows=1, cols=2, subplot_titles=("Truncate前", "Truncate後"))

    # Truncate前
    fig.add_trace(
        go.Histogram(x=df_original[column], name="元データ", marker_color="#3b82f6", opacity=0.7),
        row=1, col=1
    )
    if lower_val is not None:
        fig.add_vline(x=lower_val, line_dash="dash", line_color="red", row=1, col=1)
    if upper_val is not None:
        fig.add_vline(x=upper_val, line_dash="dash", line_color="red", row=1, col=1)

    # Truncate後
    fig.add_trace(
        go.Histogram(x=df_truncated[column], name="Truncate後", marker_color="#22c55e", opacity=0.7),
        row=1, col=2
    )

    fig.update_layout(height=350, showlegend=False)
    return fig


def create_prediction_vs_actual_plot(y_train, y_train_pred, y_test, y_test_pred,
                                     train_r2: float, test_r2: float,
                                     show_train: bool = True, show_test: bool = True,
                                     prediction_point: float = None):
    """予測 vs 実測の散布図を作成"""
    fig = go.Figure()

    if show_train:
        fig.add_trace(go.Scatter(
            x=y_train,
            y=y_train_pred,
            mode="markers",
            name=f"訓練 (R²={train_r2:.3f})",
            marker=dict(color="#3b82f6", opacity=0.5, size=5)
        ))

    if show_test:
        fig.add_trace(go.Scatter(
            x=y_test,
            y=y_test_pred,
            mode="markers",
            name=f"検証 (R²={test_r2:.3f})",
            marker=dict(color="#22c55e", opacity=0.6, size=6)
        ))

    # 理想線
    all_y = np.concatenate([y_train, y_test])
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
    if prediction_point is not None:
        fig.add_trace(go.Scatter(
            x=[prediction_point],
            y=[prediction_point],
            mode="markers",
            name=f"今回の予測: {prediction_point:.4f}",
            marker=dict(
                color="#f59e0b",
                size=20,
                symbol="star",
                line=dict(color="white", width=2)
            )
        ))
        fig.add_hline(y=prediction_point, line_dash="dot", line_color="#f59e0b", opacity=0.5)
        fig.add_vline(x=prediction_point, line_dash="dot", line_color="#f59e0b", opacity=0.5)

    fig.update_layout(
        xaxis_title="実測値",
        yaxis_title="予測値",
        height=500,
        legend=dict(yanchor="top", y=0.99, xanchor="left", x=0.01)
    )
    return fig


def create_confusion_matrix_plot(cm, labels: list, title: str = None):
    """混同行列のヒートマップを作成"""
    fig = px.imshow(
        cm,
        labels=dict(x="予測", y="実測", color="件数"),
        x=labels,
        y=labels,
        text_auto=True,
        color_continuous_scale="Blues"
    )
    if title:
        fig.update_layout(title=title)
    fig.update_layout(height=350)
    return fig


def create_roc_curve_plot(fpr, tpr, roc_auc: float):
    """ROC曲線を作成"""
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=fpr, y=tpr,
        mode='lines',
        name=f'ROC曲線 (AUC = {roc_auc:.3f})',
        line=dict(color='#3b82f6', width=2)
    ))
    fig.add_trace(go.Scatter(
        x=[0, 1], y=[0, 1],
        mode='lines',
        name='ランダム分類器',
        line=dict(dash='dash', color='gray')
    ))
    fig.update_layout(
        xaxis_title='False Positive Rate',
        yaxis_title='True Positive Rate',
        title='ROC曲線',
        height=400,
        xaxis=dict(range=[0, 1]),
        yaxis=dict(range=[0, 1])
    )
    return fig


def create_feature_importance_plot(importance_dict: dict, title: str = "特徴量重要度"):
    """特徴量重要度の横棒グラフを作成"""
    importance_df = pd.DataFrame({
        "特徴量": list(importance_dict.keys()),
        "重要度": list(importance_dict.values())
    })
    importance_df = importance_df.sort_values("重要度", ascending=True)

    fig = px.bar(
        importance_df,
        x="重要度",
        y="特徴量",
        orientation='h',
        color="重要度",
        color_continuous_scale="Blues",
        title=title
    )
    fig.update_layout(
        height=max(300, len(importance_df) * 40),
        showlegend=False,
        coloraxis_showscale=False
    )
    return fig


def create_probability_distribution_plot(y_test, y_test_proba, labels: list,
                                         prediction_prob: float = None):
    """予測確率の分布ヒストグラムを作成"""
    fig = go.Figure()

    # クラス0
    mask_0 = y_test == 0
    fig.add_trace(go.Histogram(
        x=y_test_proba[mask_0],
        name=f"実際: {labels[0]}",
        marker_color="#ef4444",
        opacity=0.6,
        nbinsx=30
    ))

    # クラス1
    mask_1 = y_test == 1
    fig.add_trace(go.Histogram(
        x=y_test_proba[mask_1],
        name=f"実際: {labels[1]}",
        marker_color="#22c55e",
        opacity=0.6,
        nbinsx=30
    ))

    # 決定境界
    fig.add_vline(x=0.5, line_dash="dash", line_color="gray", annotation_text="決定境界 (0.5)")

    # 予測結果をオーバーレイ
    if prediction_prob is not None:
        fig.add_vline(x=prediction_prob, line_dash="dot", line_color="#f59e0b", line_width=3,
                      annotation_text=f"予測: {prediction_prob:.2%}")

    fig.update_layout(
        xaxis_title=f"P({labels[1]})",
        yaxis_title="件数",
        height=400,
        barmode='overlay',
        xaxis=dict(range=[0, 1]),
        legend=dict(yanchor="top", y=0.99, xanchor="right", x=0.99)
    )
    return fig
