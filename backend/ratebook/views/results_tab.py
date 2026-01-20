"""
Results Tab - 結果表示・分析

Phase 4: 最適化結果の分析とレポート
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

from ratebook.lib import (
    DemandModel,
    PricingEngine,
    RatebookOptimizer,
    Ratebook,
)
from ratebook.lib.optimizer import OptimizationResult


def render_results_tab():
    """Results タブをレンダリング"""
    st.header("📊 Optimization Results")
    st.caption("最適化結果の分析とレポート")

    # タブ
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📈 Summary",
        "📊 Efficient Frontier",
        "🔍 Segment Analysis",
        "🔮 What-If Simulation",
        "📄 Export",
    ])

    with tab1:
        # 最適化結果の確認
        if "optimization_result" not in st.session_state or not st.session_state.optimization_result:
            st.info("⚡ Optimizerタブで最適化を実行してください")
            _render_placeholder()
        else:
            result: OptimizationResult = st.session_state.optimization_result
            _render_summary_tab(result)

    with tab2:
        _render_efficient_frontier_tab()

    with tab3:
        if "optimization_result" in st.session_state and st.session_state.optimization_result:
            _render_segment_analysis_tab(st.session_state.optimization_result)
        else:
            st.info("⚡ Optimizerタブで最適化を実行してください")

    with tab4:
        if "optimization_result" in st.session_state and st.session_state.optimization_result:
            _render_whatif_tab(st.session_state.optimization_result)
        else:
            st.info("⚡ Optimizerタブで最適化を実行してください")

    with tab5:
        if "optimization_result" in st.session_state and st.session_state.optimization_result:
            _render_export_tab(st.session_state.optimization_result)
        else:
            st.info("⚡ Optimizerタブで最適化を実行してください")


def _render_placeholder():
    """プレースホルダー表示"""
    st.markdown("""
    ### 分析機能

    1. **Summary**: 最適化前後の比較サマリー
    2. **Efficient Frontier**: γ（ボリューム制約）ごとのマージン-CVRトレードオフ
    3. **Segment Analysis**: 因子ごとの影響分析
    4. **What-If Simulation**: レート係数の変更シミュレーション
    5. **Export**: レポート出力
    """)


def _render_efficient_frontier_tab():
    """効率的フロンティアタブ"""
    st.subheader("Efficient Frontier")
    st.caption("ボリューム制約（γ）ごとのマージン-CVRトレードオフを可視化")

    # データソース選択
    data_source = st.radio(
        "データソース",
        options=["session", "database"],
        format_func=lambda x: "セッション（バッチ実行結果）" if x == "session" else "データベース履歴",
        horizontal=True,
        key="frontier_data_source",
    )

    if data_source == "session":
        _render_session_frontier()
    else:
        _render_database_frontier()


def _render_session_frontier():
    """セッションのバッチ結果から効率的フロンティアを表示"""
    if "batch_results" not in st.session_state or not st.session_state.batch_results:
        st.info("📊 Optimizerタブで「バッチ実行」を行うとここに結果が表示されます")
        return

    results = st.session_state.batch_results

    # データ準備
    data = []
    for r in results:
        result = r["result"]
        n_customers = len(st.session_state.df) if "df" in st.session_state else 1000
        data.append({
            "γ (%)": r["gamma_pct"],
            "期待マージン": result.optimized_margin,
            "期待CVR (%)": result.optimized_volume / n_customers * 100,
            "期待成約数": result.optimized_volume,
            "マージン改善 (%)": result.margin_improvement_pct,
            "成功": result.success,
        })

    df = pd.DataFrame(data)

    # テーブル表示
    st.markdown("**最適化結果一覧**")
    st.dataframe(
        df.style.format({
            "期待マージン": "¥{:,.0f}",
            "期待CVR (%)": "{:.1f}%",
            "期待成約数": "{:.1f}",
            "マージン改善 (%)": "{:+.1f}%",
        }),
        use_container_width=True,
        hide_index=True,
    )

    # プロット
    _render_frontier_plot(df)


def _render_database_frontier():
    """データベース履歴から効率的フロンティアを表示"""
    from lib import get_supabase_client
    from ratebook.lib import RatebookDB

    supabase = get_supabase_client()
    if not supabase:
        st.warning("⚠️ Supabase未接続")
        return

    ratebook_id = st.session_state.get("ratebook_id")
    if not ratebook_id:
        st.info("📋 レートブックをDBに保存してから履歴を表示できます")
        return

    db = RatebookDB(supabase)
    runs = db.get_optimization_runs(ratebook_id, limit=50)

    if not runs:
        st.info("📊 まだ最適化履歴がありません")
        return

    # データ準備
    data = []
    for run in runs:
        constraints = run.get("constraints", {}) or {}
        volume_target = constraints.get("volume_target")

        if volume_target is None:
            continue  # γがない結果はスキップ

        n_customers = len(st.session_state.df) if "df" in st.session_state else 1000
        optimized_volume = run.get("optimized_volume", 0)

        data.append({
            "γ (%)": volume_target * 100,
            "期待マージン": run.get("optimized_margin", 0),
            "期待CVR (%)": optimized_volume / n_customers * 100 if n_customers > 0 else 0,
            "期待成約数": optimized_volume,
            "マージン改善 (%)": run.get("margin_improvement_pct", 0),
            "成功": run.get("success", False),
            "実行日時": run.get("created_at", ""),
        })

    if not data:
        st.info("📊 γ（ボリューム目標）が設定された最適化結果がありません")
        return

    df = pd.DataFrame(data)

    # 最新の結果のみ表示するオプション
    show_latest = st.checkbox("同じγ値は最新のみ表示", value=True, key="show_latest_only")

    if show_latest:
        df = df.sort_values("実行日時", ascending=False).drop_duplicates(subset=["γ (%)"], keep="first")
        df = df.sort_values("γ (%)")

    # テーブル表示
    st.markdown("**DB履歴**")
    st.dataframe(
        df.style.format({
            "期待マージン": "¥{:,.0f}",
            "期待CVR (%)": "{:.1f}%",
            "期待成約数": "{:.1f}",
            "マージン改善 (%)": "{:+.1f}%",
        }),
        use_container_width=True,
        hide_index=True,
    )

    # プロット
    _render_frontier_plot(df)


def _render_frontier_plot(df: pd.DataFrame):
    """効率的フロンティアのプロット"""
    st.markdown("---")
    st.markdown("**効率的フロンティア**")

    # ソート
    df_sorted = df.sort_values("γ (%)")

    # 2軸プロット
    fig = make_subplots(specs=[[{"secondary_y": True}]])

    # マージン（左軸）
    fig.add_trace(
        go.Scatter(
            x=df_sorted["γ (%)"],
            y=df_sorted["期待マージン"],
            mode="lines+markers",
            name="期待マージン",
            line=dict(color="#22c55e", width=2),
            marker=dict(size=8),
        ),
        secondary_y=False,
    )

    # CVR（右軸）
    fig.add_trace(
        go.Scatter(
            x=df_sorted["γ (%)"],
            y=df_sorted["期待CVR (%)"],
            mode="lines+markers",
            name="期待CVR",
            line=dict(color="#3b82f6", width=2),
            marker=dict(size=8),
        ),
        secondary_y=True,
    )

    fig.update_layout(
        height=400,
        xaxis_title="γ（ボリューム目標, %）",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig.update_yaxes(title_text="期待マージン (¥)", secondary_y=False, tickformat=",")
    fig.update_yaxes(title_text="期待CVR (%)", secondary_y=True)

    st.plotly_chart(fig, use_container_width=True)

    # トレードオフチャート（マージン vs CVR）
    st.markdown("**マージン vs CVR トレードオフ**")

    fig2 = go.Figure()

    fig2.add_trace(go.Scatter(
        x=df_sorted["期待CVR (%)"],
        y=df_sorted["期待マージン"],
        mode="lines+markers+text",
        text=[f"γ={g:.0f}%" for g in df_sorted["γ (%)"]],
        textposition="top center",
        marker=dict(
            size=12,
            color=df_sorted["γ (%)"],
            colorscale="Viridis",
            showscale=True,
            colorbar=dict(title="γ (%)"),
        ),
        line=dict(color="rgba(0,0,0,0.3)", width=1),
    ))

    fig2.update_layout(
        height=400,
        xaxis_title="期待CVR (%)",
        yaxis_title="期待マージン (¥)",
        yaxis_tickformat=",",
    )

    st.plotly_chart(fig2, use_container_width=True)

    # インサイト
    if len(df_sorted) > 1:
        st.markdown("**インサイト**")

        max_margin_row = df_sorted.loc[df_sorted["期待マージン"].idxmax()]
        max_cvr_row = df_sorted.loc[df_sorted["期待CVR (%)"].idxmax()]

        col1, col2 = st.columns(2)

        with col1:
            st.success(f"💰 最大マージン: γ={max_margin_row['γ (%)']:.0f}% で ¥{max_margin_row['期待マージン']:,.0f}")

        with col2:
            st.info(f"📈 最大CVR: γ={max_cvr_row['γ (%)']:.0f}% で {max_cvr_row['期待CVR (%)']:.1f}%")


def _render_summary_tab(result: OptimizationResult):
    """サマリータブ"""
    st.subheader("最適化サマリー")

    # KPIカード
    col1, col2, col3 = st.columns(3)

    with col1:
        _render_kpi_card(
            "マージン改善",
            f"{result.margin_improvement_pct:+.1f}%",
            f"¥{result.margin_improvement:+,.0f}",
            "green" if result.margin_improvement > 0 else "red",
        )

    with col2:
        volume_change = result.optimized_volume - result.initial_volume
        volume_change_pct = volume_change / result.initial_volume * 100
        _render_kpi_card(
            "ボリューム変化",
            f"{volume_change_pct:+.1f}%",
            f"{volume_change:+.1f}件",
            "green" if volume_change >= 0 else "orange",
        )

    with col3:
        _render_kpi_card(
            "収束状況",
            "成功" if result.success else "未収束",
            f"{result.iterations}回反復",
            "green" if result.success else "orange",
        )

    st.divider()

    # Before/After比較チャート
    col1, col2 = st.columns(2)

    with col1:
        _render_margin_comparison_chart(result)

    with col2:
        _render_volume_comparison_chart(result)

    st.divider()

    # レート係数の変化
    st.markdown("### レート係数の変化")
    _render_rate_changes_chart(result)


def _render_kpi_card(title: str, value: str, subtitle: str, color: str):
    """KPIカードを表示"""
    color_map = {
        "green": "#22c55e",
        "red": "#ef4444",
        "orange": "#f97316",
        "blue": "#3b82f6",
    }

    st.markdown(f"""
    <div style="
        background: linear-gradient(135deg, {color_map.get(color, '#3b82f6')}22, {color_map.get(color, '#3b82f6')}11);
        border-left: 4px solid {color_map.get(color, '#3b82f6')};
        padding: 1rem;
        border-radius: 0.5rem;
    ">
        <p style="margin: 0; color: #666; font-size: 0.9rem;">{title}</p>
        <p style="margin: 0.25rem 0; font-size: 1.8rem; font-weight: bold;">{value}</p>
        <p style="margin: 0; color: #888; font-size: 0.8rem;">{subtitle}</p>
    </div>
    """, unsafe_allow_html=True)


def _render_margin_comparison_chart(result: OptimizationResult):
    """マージン比較チャート"""
    st.markdown("**期待マージン比較**")

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=["Before", "After"],
        y=[result.initial_margin, result.optimized_margin],
        marker_color=["#94a3b8", "#22c55e"],
        text=[f"¥{result.initial_margin:,.0f}", f"¥{result.optimized_margin:,.0f}"],
        textposition="auto",
    ))

    fig.update_layout(
        height=300,
        yaxis_title="期待マージン (¥)",
        showlegend=False,
    )

    st.plotly_chart(fig, use_container_width=True)


def _render_volume_comparison_chart(result: OptimizationResult):
    """ボリューム比較チャート"""
    st.markdown("**期待成約数比較**")

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=["Before", "After"],
        y=[result.initial_volume, result.optimized_volume],
        marker_color=["#94a3b8", "#3b82f6"],
        text=[f"{result.initial_volume:.1f}", f"{result.optimized_volume:.1f}"],
        textposition="auto",
    ))

    fig.update_layout(
        height=300,
        yaxis_title="期待成約数",
        showlegend=False,
    )

    st.plotly_chart(fig, use_container_width=True)


def _render_rate_changes_chart(result: OptimizationResult):
    """レート係数変化チャート"""
    ratebook = st.session_state.ratebook
    pricing_engine = PricingEngine(ratebook)
    initial_rates = pricing_engine.get_rate_vector()

    # データ準備
    data = []
    for i, name in enumerate(result.rate_names):
        initial = initial_rates[i]
        optimized = result.optimized_rates[i]
        change_pct = (optimized - initial) / initial * 100

        # 因子名とカテゴリを分離
        parts = name.split("_", 1)
        factor = parts[0] if len(parts) > 1 else name
        category = parts[1] if len(parts) > 1 else ""

        data.append({
            "name": name,
            "factor": factor,
            "category": category,
            "initial": initial,
            "optimized": optimized,
            "change_pct": change_pct,
        })

    df = pd.DataFrame(data)

    # 因子ごとにグループ化したチャート
    fig = px.bar(
        df,
        x="change_pct",
        y="name",
        color="factor",
        orientation="h",
        labels={"change_pct": "Change (%)", "name": "", "factor": "Factor"},
    )

    fig.add_vline(x=0, line_dash="dash", line_color="gray", opacity=0.5)

    fig.update_layout(
        height=max(400, len(df) * 30),
        xaxis_title="Change (%)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )

    st.plotly_chart(fig, use_container_width=True)


def _render_segment_analysis_tab(result: OptimizationResult):
    """セグメント分析タブ"""
    st.subheader("セグメント分析")

    if "df" not in st.session_state or st.session_state.df is None:
        st.warning("データがありません")
        return

    df = st.session_state.df
    ratebook = st.session_state.ratebook

    # 因子選択
    factor_names = [f.name for f in ratebook.factors]

    col1, col2 = st.columns([1, 2])

    with col1:
        selected_factor = st.selectbox(
            "分析する因子",
            options=factor_names,
            key="segment_factor",
        )

    if selected_factor:
        _render_factor_analysis(selected_factor, result)


def _render_factor_analysis(factor_name: str, result: OptimizationResult):
    """因子ごとの分析"""
    ratebook = st.session_state.ratebook
    pricing_engine = PricingEngine(ratebook)
    initial_rates = pricing_engine.get_rate_vector()

    # この因子に関連するレートを抽出
    factor_data = []
    for i, name in enumerate(result.rate_names):
        if name.startswith(f"{factor_name}_"):
            category = name[len(factor_name) + 1:]
            initial = initial_rates[i]
            optimized = result.optimized_rates[i]
            change_pct = (optimized - initial) / initial * 100

            factor_data.append({
                "category": category,
                "initial_rate": initial,
                "optimized_rate": optimized,
                "change_pct": change_pct,
            })

    if not factor_data:
        st.info(f"因子 '{factor_name}' のデータがありません")
        return

    factor_df = pd.DataFrame(factor_data)

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**レート係数テーブル**")
        st.dataframe(
            factor_df.style.format({
                "initial_rate": "{:.3f}",
                "optimized_rate": "{:.3f}",
                "change_pct": "{:+.1f}%",
            }),
            use_container_width=True,
            hide_index=True,
        )

    with col2:
        st.markdown("**カテゴリ別変化率**")

        fig = go.Figure()

        fig.add_trace(go.Bar(
            x=factor_df["category"],
            y=factor_df["change_pct"],
            marker_color=[
                "#22c55e" if c > 0 else "#ef4444"
                for c in factor_df["change_pct"]
            ],
            text=[f"{c:+.1f}%" for c in factor_df["change_pct"]],
            textposition="outside",
        ))

        fig.add_hline(y=0, line_dash="dash", line_color="gray", opacity=0.5)

        fig.update_layout(
            height=300,
            yaxis_title="Change (%)",
            xaxis_title="Category",
        )

        st.plotly_chart(fig, use_container_width=True)

    # 解釈
    st.markdown("---")
    st.markdown("**分析インサイト**")

    max_increase = factor_df.loc[factor_df["change_pct"].idxmax()]
    max_decrease = factor_df.loc[factor_df["change_pct"].idxmin()]

    col1, col2 = st.columns(2)

    with col1:
        st.success(f"📈 最も上昇: **{max_increase['category']}** ({max_increase['change_pct']:+.1f}%)")
        st.caption("この区分では価格を上げてもマージン改善が見込める")

    with col2:
        st.error(f"📉 最も下降: **{max_decrease['category']}** ({max_decrease['change_pct']:+.1f}%)")
        st.caption("この区分では価格を下げて成約率を上げる方が効率的")


def _render_whatif_tab(result: OptimizationResult):
    """What-Ifシミュレーションタブ"""
    st.subheader("What-If Simulation")
    st.caption("特定のレート係数を変更した場合の影響をシミュレート")

    ratebook = st.session_state.ratebook
    pricing_engine = PricingEngine(ratebook)

    # レート係数選択
    col1, col2 = st.columns([2, 1])

    with col1:
        selected_rate = st.selectbox(
            "変更するレート係数",
            options=result.rate_names,
            key="whatif_rate",
        )

    if selected_rate:
        idx = result.rate_names.index(selected_rate)
        current_rate = result.optimized_rates[idx]

        with col2:
            new_rate = st.number_input(
                "新しいレート",
                min_value=0.01,
                max_value=3.0,
                value=float(current_rate),
                step=0.05,
                key="whatif_new_rate",
            )

        # シミュレーション結果
        if abs(new_rate - current_rate) > 0.001:
            _render_whatif_simulation(selected_rate, current_rate, new_rate, result)
        else:
            st.info("レート係数を変更するとシミュレーション結果が表示されます")


def _render_whatif_simulation(rate_name: str, current: float, new: float, result: OptimizationResult):
    """What-Ifシミュレーション結果"""
    st.markdown("---")
    st.markdown("### シミュレーション結果")

    # 変化率の計算
    rate_change_pct = (new - current) / current * 100

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric(
            "レート変化",
            f"{new:.3f}",
            f"{rate_change_pct:+.1f}% (from {current:.3f})",
        )

    # 簡易的な影響推定（実際の実装ではoptimizerを再実行）
    # ここでは線形近似で表示
    estimated_margin_impact = result.optimized_margin * (rate_change_pct / 100) * 0.1
    estimated_volume_impact = result.optimized_volume * (-rate_change_pct / 100) * 0.05

    with col2:
        st.metric(
            "推定マージン影響",
            f"¥{estimated_margin_impact:+,.0f}",
            help="線形近似による推定値",
        )

    with col3:
        st.metric(
            "推定ボリューム影響",
            f"{estimated_volume_impact:+.1f}件",
            help="線形近似による推定値",
        )

    st.caption("※ 実際の影響は非線形であり、正確な値を得るには再最適化が必要です")


def _render_export_tab(result: OptimizationResult):
    """エクスポートタブ"""
    st.subheader("Export Options")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### 📊 レポート")

        # サマリーレポート
        if st.button("📄 サマリーレポート (CSV)", key="export_summary_csv"):
            _export_summary_csv(result)

        if st.button("📋 レート比較表 (CSV)", key="export_rates_csv"):
            _export_rates_csv(result)

    with col2:
        st.markdown("### 📦 データ")

        if st.button("💾 最適化済みレートブック (JSON)", key="export_ratebook_json"):
            _export_optimized_ratebook_json(result)

        if st.button("📊 全結果データ (JSON)", key="export_full_json"):
            _export_full_result_json(result)


def _export_summary_csv(result: OptimizationResult):
    """サマリーCSVをエクスポート"""
    summary_data = {
        "Metric": [
            "Initial Margin",
            "Optimized Margin",
            "Margin Improvement",
            "Margin Improvement (%)",
            "Initial Volume",
            "Optimized Volume",
            "Volume Change (%)",
            "Iterations",
            "Status",
        ],
        "Value": [
            f"¥{result.initial_margin:,.0f}",
            f"¥{result.optimized_margin:,.0f}",
            f"¥{result.margin_improvement:+,.0f}",
            f"{result.margin_improvement_pct:+.1f}%",
            f"{result.initial_volume:.1f}",
            f"{result.optimized_volume:.1f}",
            f"{(result.optimized_volume - result.initial_volume) / result.initial_volume * 100:+.1f}%",
            str(result.iterations),
            "Success" if result.success else "Not Converged",
        ],
    }

    df = pd.DataFrame(summary_data)
    csv = df.to_csv(index=False)

    # ダウンロードボタンを先に表示
    st.download_button(
        label="⬇️ ダウンロード",
        data=csv,
        file_name="optimization_summary.csv",
        mime="text/csv",
    )

    # UI上でrawデータを表示
    with st.expander("📋 Raw CSV データ"):
        st.dataframe(df, use_container_width=True, hide_index=True)


def _export_rates_csv(result: OptimizationResult):
    """レート比較CSVをエクスポート"""
    import numpy as np

    # debug_infoから初期レートを取得（ratebookは適用後で変更されている可能性があるため）
    if hasattr(result, 'debug_info') and result.debug_info and 'initial_rates' in result.debug_info:
        initial_rates = np.array(result.debug_info['initial_rates'])
    else:
        # フォールバック: ratebookから取得
        ratebook = st.session_state.ratebook
        pricing_engine = PricingEngine(ratebook)
        initial_rates = pricing_engine.get_rate_vector()

    data = []
    for i, name in enumerate(result.rate_names):
        data.append({
            "Rate Name": name,
            "Initial": initial_rates[i],
            "Optimized": result.optimized_rates[i],
            "Change (%)": (result.optimized_rates[i] - initial_rates[i]) / initial_rates[i] * 100,
        })

    df = pd.DataFrame(data)
    csv = df.to_csv(index=False)

    # ダウンロードボタンを先に表示
    st.download_button(
        label="⬇️ ダウンロード",
        data=csv,
        file_name="rate_comparison.csv",
        mime="text/csv",
    )

    # UI上でrawデータを表示
    with st.expander("📋 Raw CSV データ"):
        st.dataframe(
            df.style.format({
                "Initial": "{:.3f}",
                "Optimized": "{:.3f}",
                "Change (%)": "{:+.1f}%",
            }),
            use_container_width=True,
            hide_index=True,
        )


def _export_optimized_ratebook_json(result: OptimizationResult):
    """最適化済みレートブックをJSONでエクスポート"""
    import json

    ratebook = st.session_state.ratebook
    pricing_engine = PricingEngine(ratebook)

    # 最適化されたレートを適用
    pricing_engine.set_rate_vector(result.optimized_rates)

    # エクスポート
    rb_dict = _to_native(ratebook.to_dict())
    rb_dict["optimization_applied"] = True
    rb_dict["optimization_margin_improvement_pct"] = _to_native(result.margin_improvement_pct)

    json_str = json.dumps(rb_dict, indent=2, ensure_ascii=False)

    # ダウンロードボタンを先に表示
    st.download_button(
        label="⬇️ ダウンロード",
        data=json_str,
        file_name="optimized_ratebook.json",
        mime="application/json",
    )

    # UI上でrawデータを表示
    with st.expander("📋 Raw JSON データ"):
        st.code(json_str, language="json")


def _to_native(obj):
    """numpy型をPythonネイティブ型に変換"""
    import numpy as np

    if isinstance(obj, (np.bool_, np.generic)):
        return obj.item()
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, dict):
        return {k: _to_native(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_native(v) for v in obj]
    return obj


def _export_full_result_json(result: OptimizationResult):
    """全結果データをJSONでエクスポート"""
    import json

    result_dict = {
        "success": _to_native(result.success),
        "message": result.message,
        "rate_names": result.rate_names,
        "optimized_rates": result.optimized_rates.tolist(),
        "initial_margin": _to_native(result.initial_margin),
        "optimized_margin": _to_native(result.optimized_margin),
        "margin_improvement": _to_native(result.margin_improvement),
        "margin_improvement_pct": _to_native(result.margin_improvement_pct),
        "initial_volume": _to_native(result.initial_volume),
        "optimized_volume": _to_native(result.optimized_volume),
        "iterations": _to_native(result.iterations),
    }

    # 制約条件も追加
    if "optimization_constraints" in st.session_state:
        constraints = st.session_state.optimization_constraints
        result_dict["constraints"] = _to_native(vars(constraints))

    # debug_infoも追加（あれば）
    if hasattr(result, 'debug_info') and result.debug_info:
        result_dict["debug_info"] = _to_native(result.debug_info)

    json_str = json.dumps(result_dict, indent=2, ensure_ascii=False)

    # ダウンロードボタンを先に表示
    st.download_button(
        label="⬇️ ダウンロード",
        data=json_str,
        file_name="optimization_result.json",
        mime="application/json",
    )

    # UI上でrawデータを表示
    with st.expander("📋 Raw JSON データ"):
        st.code(json_str, language="json")
