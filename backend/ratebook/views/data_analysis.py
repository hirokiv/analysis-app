"""
Data Analysis Tab - サンプルデータの分析

生成されたサンプルデータの統計量と価格弾力性の自動分析
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import sys
from pathlib import Path

# パス追加
sys.path.insert(0, str(Path(__file__).parent.parent.parent))


def render_data_analysis_tab():
    """Data Analysis タブをレンダリング（後方互換性）"""
    # 個別タブに分離されたため、このまま両方を表示
    render_statistics_tab()


def render_data_overview_tab():
    """Data Overview タブをレンダリング - 生データの確認"""
    st.header("📋 Data Overview")
    st.caption("読み込まれたデータの確認")

    # データ確認
    if "df" not in st.session_state or st.session_state.df is None:
        st.warning("⚠️ データがありません")
        st.caption("サイドバーの「サンプルデータ＆レートブックを読込」ボタンでデータを生成してください")
        return

    df = st.session_state.df

    # 基本情報
    st.subheader("基本情報")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("行数", f"{len(df):,}")
    with col2:
        st.metric("列数", len(df.columns))
    with col3:
        memory_mb = df.memory_usage(deep=True).sum() / 1024 / 1024
        st.metric("メモリ使用量", f"{memory_mb:.2f} MB")

    st.divider()

    # カラム情報
    st.subheader("カラム情報")
    col_info = pd.DataFrame({
        "カラム名": df.columns,
        "データ型": df.dtypes.astype(str).values,
        "非Null数": df.count().values,
        "Null数": df.isnull().sum().values,
        "ユニーク数": df.nunique().values,
    })
    st.dataframe(col_info, use_container_width=True, hide_index=True)

    st.divider()

    # 生データプレビュー
    st.subheader("データプレビュー")
    n_rows = st.slider("表示行数", min_value=5, max_value=100, value=20, step=5)
    st.dataframe(df.head(n_rows), use_container_width=True)

    st.divider()

    # 特徴量とメタ列の分類
    st.subheader("カラム分類")
    feature_cols = [c for c in df.columns if not c.startswith("_") and c != "conversion"]
    meta_cols = [c for c in df.columns if c.startswith("_")]
    target_col = "conversion" if "conversion" in df.columns else None

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown("**特徴量（モデル学習用）**")
        for col in feature_cols:
            dtype = str(df[col].dtype)
            st.caption(f"• `{col}` ({dtype})")

    with col2:
        st.markdown("**目的変数**")
        if target_col:
            st.caption(f"• `{target_col}` ({df[target_col].dtype})")
        else:
            st.caption("なし")

    with col3:
        st.markdown("**メタ列（_prefix、最適化用）**")
        for col in meta_cols:
            dtype = str(df[col].dtype)
            st.caption(f"• `{col}` ({dtype})")


def render_statistics_tab():
    """Statistics タブをレンダリング"""
    st.header("📊 Statistics")
    st.caption("サンプルデータの統計量（ydata-profiling）")

    # データ確認
    if "df" not in st.session_state or st.session_state.df is None:
        st.warning("⚠️ データがありません")
        st.caption("サイドバーの「サンプルデータ生成」ボタンでデータを生成してください")
        return

    df = st.session_state.df
    _render_profiling_tab(df)


def render_price_elasticity_tab():
    """Price Elasticity Analysis タブをレンダリング"""
    st.header("💰 Price Elasticity Analysis")
    st.caption("price_ratio と conversion の関係を自動分析")

    # データ確認
    if "df" not in st.session_state or st.session_state.df is None:
        st.warning("⚠️ データがありません")
        st.caption("サイドバーの「サンプルデータ生成」ボタンでデータを生成してください")
        return

    df = st.session_state.df
    _render_elasticity_tab(df)


def _render_profiling_tab(df: pd.DataFrame):
    """ydata-profilingによる統計量表示"""
    st.subheader("データ統計量")

    # 基本情報
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("レコード数", f"{len(df):,}")
    with col2:
        st.metric("列数", len(df.columns))
    with col3:
        # 特徴量のみカウント
        feature_cols = [c for c in df.columns if not c.startswith("_") and c != "conversion"]
        st.metric("特徴量数", len(feature_cols))
    with col4:
        if "conversion" in df.columns:
            st.metric("成約率", f"{df['conversion'].mean():.1%}")

    st.divider()

    # プロファイリングレポート生成
    if st.button("📊 詳細レポートを生成", type="primary", key="generate_profile"):
        _generate_profile_report(df)

    # キャッシュされたレポートがあれば表示
    if "profile_report_html" in st.session_state:
        st.components.v1.html(
            st.session_state.profile_report_html,
            height=800,
            scrolling=True,
        )
    else:
        # 簡易統計を表示
        _render_quick_stats(df)


def _generate_profile_report(df: pd.DataFrame):
    """ydata-profilingレポートを生成"""
    with st.spinner("プロファイリングレポートを生成中...（初回は時間がかかります）"):
        try:
            from ydata_profiling import ProfileReport

            # 分析対象の列を選択（_prefixを除外）
            analysis_cols = [c for c in df.columns if not c.startswith("_")]
            df_analysis = df[analysis_cols]

            # レポート生成（軽量モード）
            profile = ProfileReport(
                df_analysis,
                title="Sample Data Profile",
                minimal=True,  # 軽量モード
                explorative=True,
                progress_bar=False,
            )

            # HTMLを取得
            html = profile.to_html()
            st.session_state.profile_report_html = html

            st.success("✅ レポート生成完了")
            st.rerun()

        except Exception as e:
            st.error(f"レポート生成エラー: {e}")


def _render_quick_stats(df: pd.DataFrame):
    """簡易統計を表示"""
    st.markdown("### クイック統計")

    # 分析対象の列
    analysis_cols = [c for c in df.columns if not c.startswith("_")]
    df_analysis = df[analysis_cols]

    # 数値列の統計（boolもpd.get_dummies由来のダミー変数として含める）
    # pandasバージョンによりbool/boolean/uint8などで作成されるため全て含める
    numeric_cols = df_analysis.select_dtypes(include=['number', 'bool', 'boolean']).columns.tolist()

    # デバッグ: データ型の確認
    with st.expander("🔍 デバッグ: カラムとデータ型", expanded=False):
        st.write(f"分析対象列数: {len(analysis_cols)}")
        st.write(f"数値列数: {len(numeric_cols)}")
        st.write("データ型:")
        st.dataframe(df_analysis.dtypes.reset_index().rename(columns={"index": "column", 0: "dtype"}))

    if numeric_cols:
        st.markdown("**数値変数の統計**")
        st.dataframe(
            df_analysis[numeric_cols].describe().T.style.format("{:.3f}"),
            use_container_width=True,
        )

    # カテゴリ列の統計
    cat_cols = [c for c in analysis_cols if c not in numeric_cols]
    if cat_cols:
        st.markdown("**カテゴリ変数の分布**")
        for col in cat_cols[:5]:  # 最大5列まで
            if df_analysis[col].dtype == 'object' or df_analysis[col].nunique() < 10:
                fig = px.histogram(df_analysis, x=col, title=f"{col}の分布")
                fig.update_layout(height=250)
                st.plotly_chart(fig, use_container_width=True)

    # 相関行列
    if len(numeric_cols) > 1:
        st.markdown("**相関行列**")
        corr = df_analysis[numeric_cols].corr()
        fig = px.imshow(
            corr,
            text_auto=".2f",
            color_continuous_scale="RdBu_r",
            zmin=-1, zmax=1,
        )
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)


def _render_elasticity_tab(df: pd.DataFrame):
    """価格弾力性の自動分析"""
    st.subheader("Price Elasticity Analysis")
    st.caption("price_ratio と conversion の関係を自動分析")

    # price_ratio 列の確認
    if "price_ratio" not in df.columns:
        st.warning("⚠️ price_ratio 列がありません")
        return

    if "conversion" not in df.columns:
        st.warning("⚠️ conversion 列がありません")
        return

    # 基本的な関係性の可視化
    col1, col2 = st.columns(2)

    with col1:
        _render_price_conversion_scatter(df)

    with col2:
        _render_price_conversion_binned(df)

    st.divider()

    # 弾力性の推定
    _render_elasticity_estimation(df)

    st.divider()

    # セグメント別分析
    _render_segment_analysis(df)


def _render_price_conversion_scatter(df: pd.DataFrame):
    """価格の分布（成約/非成約別）+ フィッティングカーブ"""
    st.markdown("**Price Ratio の分布（成約/非成約別）+ 成約率カーブ**")

    from sklearn.linear_model import LogisticRegression

    # ロジスティック回帰でフィッティング
    X = df[["price_ratio"]].values
    y = df["conversion"].values
    model = LogisticRegression(max_iter=1000)
    model.fit(X, y)
    beta = model.coef_[0][0]
    intercept = model.intercept_[0]

    # フィッティングカーブ用データ
    price_range = np.linspace(0.5, 1.5, 100)
    prob_pred = 1 / (1 + np.exp(-(intercept + beta * price_range)))

    # サブプロット（2軸）
    fig = make_subplots(specs=[[{"secondary_y": True}]])

    # 非成約の密度プロット
    fig.add_trace(go.Histogram(
        x=df[df["conversion"] == 0]["price_ratio"],
        name="非成約 (0)",
        opacity=0.6,
        marker_color="#ef4444",
        histnorm="probability density",
        nbinsx=40,
    ), secondary_y=False)

    # 成約の密度プロット
    fig.add_trace(go.Histogram(
        x=df[df["conversion"] == 1]["price_ratio"],
        name="成約 (1)",
        opacity=0.6,
        marker_color="#22c55e",
        histnorm="probability density",
        nbinsx=40,
    ), secondary_y=False)

    # フィッティングカーブ（第2軸）
    fig.add_trace(go.Scatter(
        x=price_range,
        y=prob_pred,
        mode="lines",
        name="成約率 (fitted)",
        line=dict(color="#3b82f6", width=3),
    ), secondary_y=True)

    # 基準線
    fig.add_vline(x=1.0, line_dash="dash", line_color="gray", opacity=0.5)

    fig.update_layout(
        height=400,
        barmode="overlay",
        legend=dict(yanchor="top", y=0.99, xanchor="right", x=0.99),
        xaxis=dict(range=[0.5, 1.5]),
    )
    fig.update_xaxes(title_text="Price Ratio")
    fig.update_yaxes(title_text="Density", secondary_y=False)
    fig.update_yaxes(title_text="Conversion Rate", tickformat=".0%", secondary_y=True)

    st.plotly_chart(fig, use_container_width=True)

    # 統計サマリー
    col1, col2, col3 = st.columns(3)
    with col1:
        mean_0 = df[df["conversion"] == 0]["price_ratio"].mean()
        st.metric("非成約の平均", f"{mean_0:.3f}")
    with col2:
        mean_1 = df[df["conversion"] == 1]["price_ratio"].mean()
        st.metric("成約の平均", f"{mean_1:.3f}")
    with col3:
        st.metric("価格係数 β", f"{beta:.3f}")


def _render_price_conversion_binned(df: pd.DataFrame):
    """価格帯別成約率"""
    st.markdown("**価格帯別成約率**")

    # 価格帯にビニング（0.5-1.5の範囲で）
    df_temp = df.copy()
    bins = np.linspace(0.5, 1.5, 11)
    df_temp["price_bin"] = pd.cut(
        df_temp["price_ratio"],
        bins=bins,
    )

    # 価格帯別集計
    binned = df_temp.groupby("price_bin", observed=True).agg({
        "conversion": ["mean", "count"],
        "price_ratio": "mean",
    }).reset_index()
    binned.columns = ["bin", "conversion_rate", "count", "avg_price_ratio"]

    # 二項分布の標準誤差と95%信頼区間
    binned["se"] = np.sqrt(binned["conversion_rate"] * (1 - binned["conversion_rate"]) / binned["count"])
    binned["ci95"] = 1.96 * binned["se"]

    # チャート
    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=binned["avg_price_ratio"],
        y=binned["conversion_rate"],
        error_y=dict(
            type="data",
            array=binned["ci95"],
            visible=True,
            color="rgba(0,0,0,0.5)",
            thickness=1.5,
            width=3,
        ),
        marker_color=binned["conversion_rate"],
        marker_colorscale="RdYlGn_r",
        text=[f"{r:.1%}" for r in binned["conversion_rate"]],
        textposition="outside",
        hovertemplate="Price Ratio: %{x:.2f}<br>Conversion: %{y:.1%}<br>n=%{customdata}<br>95%CI: ±%{error_y.array:.1%}<extra></extra>",
        customdata=binned["count"],
    ))

    fig.update_layout(
        height=400,
        xaxis_title="Average Price Ratio",
        yaxis_title="Conversion Rate",
        yaxis_tickformat=".0%",
        xaxis=dict(range=[0.5, 1.5]),
        showlegend=False,
    )
    st.plotly_chart(fig, use_container_width=True)


def _render_elasticity_estimation(df: pd.DataFrame):
    """弾力性の推定"""
    st.markdown("### 弾力性の推定")

    # 数式の説明
    with st.expander("📐 算出根拠（数式）", expanded=False):
        st.markdown("**ロジスティック回帰モデル**")
        st.latex(r"P(\text{conversion}=1) = \sigma(\alpha + \beta \cdot \text{price\_ratio}) = \frac{1}{1 + e^{-(\alpha + \beta \cdot \text{price\_ratio})}}")

        st.markdown("**成約確率の価格微分（Marginal Effect）**")
        st.latex(r"\frac{\partial P}{\partial \text{price\_ratio}} = \beta \cdot P \cdot (1 - P)")

        st.markdown("**価格弾力性（Price Elasticity）**")
        st.caption("弾力性 = 価格が1%変化したときの成約確率の変化率")
        st.latex(r"\varepsilon = \frac{\partial P}{\partial \text{price\_ratio}} \cdot \frac{\text{price\_ratio}}{P} = \beta \cdot (1 - P) \cdot \text{price\_ratio}")

        st.markdown("**本画面での算出式**")
        st.caption("平均点での弾力性を以下の式で計算しています：")
        st.latex(r"\varepsilon_{\text{mean}} = \beta \cdot P_{\text{mean}} \cdot (1 - P_{\text{mean}}) \cdot \overline{\text{price\_ratio}}")

        st.markdown("""
        **変数の意味**
        - $\\alpha$: 切片（intercept）
        - $\\beta$: 価格係数（price coefficient）- 負の値が期待される
        - $P$: 成約確率
        - $\\text{price\\_ratio}$: 価格比率（基準価格との比）
        """)

    from sklearn.linear_model import LogisticRegression

    # 単純なロジスティック回帰でprice_ratioの効果を推定
    X = df[["price_ratio"]].values
    y = df["conversion"].values

    model = LogisticRegression(max_iter=1000)
    model.fit(X, y)

    beta = model.coef_[0][0]
    intercept = model.intercept_[0]

    # モデルをセッションに保存（Optimizerで使用）
    st.session_state.model = model
    st.session_state.model_type = "logistic"
    st.session_state.task_type = "classification"
    st.session_state.features_used = ["price_ratio"]
    st.session_state.train_result = {
        "coefficients": {"price_ratio": beta},
        "intercept": intercept,
        "accuracy": None,  # サンプルデータ分析では精度は計算しない
        "auc": None,
    }

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric(
            "価格係数 (β)",
            f"{beta:.4f}",
            help="負の値 = 価格が上がると成約率が下がる",
        )
        if beta < 0:
            st.success("✅ 期待通りの負の関係")
        else:
            st.warning("⚠️ 正の関係（予想外）")

    with col2:
        # 平均点での弾力性
        avg_price = df["price_ratio"].mean()
        avg_prob = 1 / (1 + np.exp(-(intercept + beta * avg_price)))
        elasticity = beta * avg_prob * (1 - avg_prob) * avg_price
        st.metric(
            "弾力性（平均点）",
            f"{elasticity:.3f}",
            help="1%の価格上昇による成約率変化",
        )

    with col3:
        # 10%価格上昇時の成約率変化
        base_prob = 1 / (1 + np.exp(-(intercept + beta * 1.0)))
        new_prob = 1 / (1 + np.exp(-(intercept + beta * 1.1)))
        change = (new_prob - base_prob) / base_prob * 100
        st.metric(
            "10%値上げ時",
            f"{change:+.1f}%",
            help="price_ratio 1.0→1.1 での成約率変化",
        )

    # 予測曲線
    st.markdown("**予測される成約率カーブ**")

    price_range = np.linspace(0.5, 1.5, 100)
    prob_pred = 1 / (1 + np.exp(-(intercept + beta * price_range)))

    fig = go.Figure()

    # 予測曲線
    fig.add_trace(go.Scatter(
        x=price_range,
        y=prob_pred,
        mode="lines",
        name="予測成約率",
        line=dict(color="#3b82f6", width=3),
    ))

    # 実データの集計
    df_temp = df.copy()
    bins = np.linspace(0.5, 1.5, 21)
    df_temp["price_bin"] = pd.cut(df_temp["price_ratio"], bins=bins)
    actual = df_temp.groupby("price_bin", observed=True).agg({
        "conversion": ["mean", "count"],
        "price_ratio": "mean",
    }).reset_index()
    actual.columns = ["price_bin", "conv_rate", "n", "avg_price"]

    # 二項分布の標準誤差: SE = sqrt(p*(1-p)/n)
    # 95%信頼区間: p ± 1.96 * SE
    actual["se"] = np.sqrt(actual["conv_rate"] * (1 - actual["conv_rate"]) / actual["n"])
    actual["ci95"] = 1.96 * actual["se"]

    fig.add_trace(go.Scatter(
        x=actual["avg_price"],
        y=actual["conv_rate"],
        error_y=dict(
            type="data",
            array=actual["ci95"],
            visible=True,
            color="#ef4444",
            thickness=1.5,
            width=4,
        ),
        mode="markers",
        name="実績（95% CI）",
        marker=dict(color="#ef4444", size=8),
        hovertemplate="Price: %{x:.2f}<br>Rate: %{y:.1%}<br>n=%{customdata}<extra></extra>",
        customdata=actual["n"],
    ))

    # 基準点
    fig.add_vline(x=1.0, line_dash="dash", line_color="gray", opacity=0.5)

    fig.update_layout(
        height=400,
        xaxis_title="Price Ratio",
        yaxis_title="Conversion Rate",
        yaxis_tickformat=".0%",
        xaxis=dict(range=[0.5, 1.5]),
        legend=dict(yanchor="top", y=0.99, xanchor="right", x=0.99),
    )
    st.plotly_chart(fig, use_container_width=True)


def _render_segment_analysis(df: pd.DataFrame):
    """セグメント別分析"""
    st.markdown("### セグメント別弾力性")

    # カテゴリ列を探す（_で始まる元カテゴリ列）
    segment_cols = [c for c in df.columns if c.startswith("_") and c not in ["_price", "_cost"]]

    if not segment_cols:
        st.info("セグメント列がありません")
        return

    # セグメント選択
    selected_segment = st.selectbox(
        "分析するセグメント",
        options=segment_cols,
        format_func=lambda x: x[1:],  # _を除去して表示
        key="elasticity_segment",
    )

    if selected_segment:
        _render_segment_detail(df, selected_segment)


def _render_segment_detail(df: pd.DataFrame, segment_col: str):
    """セグメント詳細分析"""
    segment_name = segment_col[1:]  # _を除去

    # セグメント別の成約率と価格感度
    segments = df[segment_col].unique()

    results = []
    for seg in segments:
        seg_df = df[df[segment_col] == seg]

        # ロジスティック回帰
        from sklearn.linear_model import LogisticRegression
        X = seg_df[["price_ratio"]].values
        y = seg_df["conversion"].values

        if len(np.unique(y)) < 2:
            continue

        model = LogisticRegression(max_iter=1000)
        model.fit(X, y)

        beta = model.coef_[0][0]
        avg_conv = seg_df["conversion"].mean()

        results.append({
            "セグメント": seg,
            "サンプル数": len(seg_df),
            "成約率": avg_conv,
            "価格係数": beta,
            "価格感度": "高" if beta < -2 else "中" if beta < -1 else "低",
        })

    results_df = pd.DataFrame(results)

    col1, col2 = st.columns([1, 1])

    with col1:
        st.markdown(f"**{segment_name}別の価格感度**")
        st.dataframe(
            results_df.style.format({
                "成約率": "{:.1%}",
                "価格係数": "{:.3f}",
            }),
            hide_index=True,
            use_container_width=True,
        )

    with col2:
        # 価格係数の比較チャート
        fig = px.bar(
            results_df,
            x="セグメント",
            y="価格係数",
            color="価格係数",
            color_continuous_scale="RdBu_r",
            color_continuous_midpoint=results_df["価格係数"].mean(),
        )
        fig.update_layout(
            height=300,
            showlegend=False,
            coloraxis_showscale=False,
        )
        fig.add_hline(y=0, line_dash="dash", line_color="gray")
        st.plotly_chart(fig, use_container_width=True)

    # インサイト
    if len(results_df) > 0:
        most_sensitive = results_df.loc[results_df["価格係数"].idxmin()]
        least_sensitive = results_df.loc[results_df["価格係数"].idxmax()]

        st.markdown("**インサイト**")
        col1, col2 = st.columns(2)
        with col1:
            st.info(f"🔻 最も価格感度が高い: **{most_sensitive['セグメント']}** (β={most_sensitive['価格係数']:.3f})")
        with col2:
            st.info(f"🔺 最も価格感度が低い: **{least_sensitive['セグメント']}** (β={least_sensitive['価格係数']:.3f})")
