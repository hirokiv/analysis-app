"""
Optimizer Tab - 最適化実行

Phase 3: レートブック最適化の実行UI
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from typing import Optional
import sys
from pathlib import Path

# パス追加
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ratebook.lib import (
    DemandModel,
    PricingEngine,
    RatebookOptimizer,
    RatebookOptimizerV2,
    Ratebook,
)
from ratebook.lib.optimizer import OptimizationConstraints, OptimizationResult


def render_optimizer_tab():
    """Optimizer タブをレンダリング"""
    st.header("⚡ Ratebook Optimizer")
    st.caption("レートブック最適化の実行")

    # 前提条件チェック
    prerequisites_ok = _check_prerequisites()

    if not prerequisites_ok:
        return

    # 制約条件設定
    st.subheader("📋 Constraints")
    constraints = _render_constraints_settings()

    st.divider()

    # 最適化実行
    st.subheader("🚀 Optimization")
    _render_optimization_section(constraints)


def _check_prerequisites() -> bool:
    """前提条件をチェック"""
    col1, col2, col3 = st.columns(3)

    # モデルチェック
    model_ok = (
        "model" in st.session_state
        and st.session_state.model is not None
        and st.session_state.get("task_type") == "classification"
    )

    # レートブックチェック
    ratebook_ok = (
        "ratebook" in st.session_state
        and st.session_state.ratebook is not None
    )

    # データチェック
    data_ok = (
        "df" in st.session_state
        and st.session_state.df is not None
        and len(st.session_state.df) > 0
    )

    with col1:
        if model_ok:
            st.success("✅ モデル")
            model_type = st.session_state.get("model_type", "unknown")
            st.caption(f"Type: {model_type}")
        else:
            st.error("❌ 分類モデルが必要")
            st.caption("Price Elasticityタブを表示してください")

    with col2:
        if ratebook_ok:
            rb = st.session_state.ratebook
            st.success(f"✅ レートブック")
            st.caption(f"{rb.name}")
        else:
            st.error("❌ レートブックが必要")
            st.caption("Ratebook Editorで作成/読込")

    with col3:
        if data_ok:
            df = st.session_state.df
            st.success(f"✅ データ")
            st.caption(f"{len(df)}件")
        else:
            st.error("❌ データが必要")
            st.caption("サイドバーでサンプルデータを生成")

    if not (model_ok and ratebook_ok and data_ok):
        st.warning("⚠️ 最適化を実行するには、データ生成 → Price Elasticityタブ表示 → レートブック読込 が必要です")
        return False

    return True


def _render_constraints_settings() -> OptimizationConstraints:
    """制約条件設定UIを描画"""
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**レート係数の制約**")
        rate_limit = st.slider(
            "変動幅（±%）",
            min_value=5,
            max_value=50,
            value=20,
            step=5,
            key="opt_rate_limit",
            help="レート係数の許容変動幅",
        )
        st.caption(f"例: 係数1.0 → {1-rate_limit/100:.2f} ~ {1+rate_limit/100:.2f}")

    with col2:
        st.markdown("**価格の制約**")
        price_limit = st.slider(
            "変動幅（±%）",
            min_value=5,
            max_value=50,
            value=30,
            step=5,
            key="opt_price_limit",
            help="顧客あたり価格の許容変動幅",
        )
        st.caption(f"例: ¥60,000 → ¥{60000*(1-price_limit/100):,.0f} ~ ¥{60000*(1+price_limit/100):,.0f}")

    # ボリューム制約（γ）
    st.markdown("**ボリューム目標 γ（CVR制約）**")

    volume_mode = st.radio(
        "モード",
        options=["none", "target"],
        format_func=lambda x: "制約なし（マージン最大化のみ）" if x == "none" else "γ目標を設定（CVR >= γ）",
        horizontal=True,
        key="opt_volume_mode",
    )

    volume_target = None
    volume_tolerance = 0.05

    if volume_mode == "target":
        col1, col2 = st.columns(2)
        with col1:
            volume_target_pct = st.slider(
                "γ: 目標CVR（%）",
                min_value=10,
                max_value=90,
                value=50,
                step=5,
                key="opt_volume_target",
                help="最適化後のCVRがこの値以上になるよう制約",
            )
            volume_target = volume_target_pct / 100
        with col2:
            volume_tolerance = st.slider(
                "許容誤差（%）",
                min_value=1,
                max_value=20,
                value=5,
                step=1,
                key="opt_volume_tolerance",
                help="目標CVRからの許容誤差",
            ) / 100
        st.caption(f"📌 目標: CVR >= {volume_target_pct}% (許容誤差: ±{volume_tolerance*100:.0f}%)")

    # オプティマイザーバージョン選択
    st.markdown("**最適化エンジン**")
    optimizer_version = st.radio(
        "バージョン",
        options=["v2", "v1"],
        format_func=lambda x: "V2 (trust-constr + 二段階最適化) 【推奨】" if x == "v2" else "V1 (SLSQP)",
        horizontal=True,
        key="optimizer_version",
        help="V2は対数空間での最適化と二段階アプローチにより、より安定した収束を実現します",
    )
    st.session_state._optimizer_version = optimizer_version

    return OptimizationConstraints(
        rate_change_limit=rate_limit / 100,
        price_change_limit=price_limit / 100,
        volume_target=volume_target,
        volume_tolerance=volume_tolerance,
    )


def _render_optimization_section(constraints: OptimizationConstraints):
    """最適化実行セクション"""

    # 最適化前の状態表示
    _render_current_state()

    st.divider()

    # 最適化モード選択
    opt_mode = st.radio(
        "最適化モード",
        options=["single", "batch"],
        format_func=lambda x: "単一実行" if x == "single" else "バッチ実行（複数γ）",
        horizontal=True,
        key="opt_mode",
    )

    if opt_mode == "single":
        # 単一最適化実行ボタン
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            # γ設定の表示
            if constraints.volume_target is not None:
                gamma_pct = constraints.volume_target * 100
                button_label = f"⚡ 最適化を実行（γ={gamma_pct:.0f}%）"
                st.caption(f"📌 CVR >= {gamma_pct:.0f}% を維持しつつマージン最大化")
            else:
                button_label = "⚡ 最適化を実行（マージン最大化）"
                st.caption("📌 CVR制約なし、マージンのみ最大化")

            if st.button(
                button_label,
                key="run_optimization",
                type="primary",
                use_container_width=True,
            ):
                _run_optimization(constraints)
    else:
        # バッチ最適化（複数γ）
        _render_batch_optimization_section(constraints)

    # 結果表示
    if "optimization_result" in st.session_state and st.session_state.optimization_result:
        st.divider()
        _render_optimization_result()


def _render_batch_optimization_section(base_constraints: OptimizationConstraints):
    """バッチ最適化セクション（複数γで実行）"""
    st.markdown("**バッチ最適化設定**")
    st.caption("複数のボリューム目標（γ）で最適化を実行し、DBに保存します")

    col1, col2, col3 = st.columns(3)

    with col1:
        gamma_min = st.number_input(
            "γ最小値（%）",
            min_value=10,
            max_value=80,
            value=30,
            step=5,
            key="batch_gamma_min",
        )

    with col2:
        gamma_max = st.number_input(
            "γ最大値（%）",
            min_value=20,
            max_value=90,
            value=70,
            step=5,
            key="batch_gamma_max",
        )

    with col3:
        gamma_step = st.number_input(
            "γステップ（%）",
            min_value=5,
            max_value=20,
            value=10,
            step=5,
            key="batch_gamma_step",
        )

    # γ値のリストを生成
    gamma_values = list(range(int(gamma_min), int(gamma_max) + 1, int(gamma_step)))
    st.caption(f"実行するγ値: {gamma_values}%")

    # 実行ボタン
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        if st.button(
            f"⚡ {len(gamma_values)}パターンを実行",
            key="run_batch_optimization",
            type="primary",
            use_container_width=True,
        ):
            _run_batch_optimization(base_constraints, gamma_values)


def _run_batch_optimization(base_constraints: OptimizationConstraints, gamma_values: list):
    """バッチ最適化を実行"""
    from lib import get_supabase_client
    from ratebook.lib import RatebookDB

    # Supabase接続確認
    supabase = get_supabase_client()
    if not supabase:
        st.error("⚠️ Supabase未接続のため、バッチ実行できません")
        return

    db = RatebookDB(supabase)

    # レートブックがDBに保存されていなければ先に保存
    ratebook_id = st.session_state.get("ratebook_id")
    if not ratebook_id:
        st.info("📋 レートブックをDBに保存中...")
        ratebook = st.session_state.ratebook
        try:
            saved = db.save_ratebook(ratebook)
            if saved:
                ratebook_id = saved.get("id")
                st.session_state.ratebook_id = ratebook_id
                st.success(f"✅ レートブックを保存しました (ID: {ratebook_id[:8]}...)")
            else:
                st.error("❌ レートブックの保存に失敗しました（詳細はコンソールを確認）")
                return
        except Exception as e:
            error_str = str(e)
            st.error(f"❌ レートブックの保存に失敗しました: {e}")
            if "relation" in error_str.lower() and "does not exist" in error_str.lower():
                st.warning("💡 ratebooksテーブルが存在しません。マイグレーションを実行してください:")
                st.code("supabase link --project-ref <your-ref>\nsupabase db push")
            return

    progress_bar = st.progress(0)
    status_text = st.empty()

    results = []
    total = len(gamma_values)

    for i, gamma_pct in enumerate(gamma_values):
        gamma = gamma_pct / 100
        status_text.text(f"γ={gamma_pct}% を最適化中... ({i+1}/{total})")

        # 制約条件をコピーしてγを設定
        constraints = OptimizationConstraints(
            rate_change_limit=base_constraints.rate_change_limit,
            price_change_limit=base_constraints.price_change_limit,
            volume_target=gamma,
            volume_tolerance=base_constraints.volume_tolerance,
        )

        try:
            # 最初の1回だけverboseでデバッグ出力
            result = _run_single_optimization(constraints, verbose=(i == 0))
            if result:
                results.append({
                    "gamma": gamma,
                    "gamma_pct": gamma_pct,
                    "result": result,
                    "constraints": constraints,
                })
        except Exception as e:
            st.warning(f"γ={gamma_pct}% でエラー: {e}")

        progress_bar.progress((i + 1) / total)

    status_text.text("DBに保存中...")

    # 結果をDBに保存
    for r in results:
        _save_single_result_to_db(db, ratebook_id, r["result"], r["constraints"])
    st.success(f"✅ {len(results)}件の結果をDBに保存しました")

    # 最後の結果をセッションに保存
    if results:
        st.session_state.optimization_result = results[-1]["result"]
        st.session_state.optimization_constraints = results[-1]["constraints"]
        st.session_state.batch_results = results

    status_text.text(f"完了: {len(results)}件の最適化を実行しました")

    # バッチ結果のイテレーション履歴プロット
    _render_batch_iteration_history(results)


def _render_batch_iteration_history(results: list):
    """バッチ最適化のイテレーション履歴をプロット"""
    if not results:
        return

    st.subheader("📈 各γのイテレーション履歴")

    from plotly.subplots import make_subplots

    # 2x2のサブプロット
    fig = make_subplots(
        rows=2, cols=2,
        subplot_titles=("総マージン vs Iteration", "CVR vs Iteration",
                       "平均価格 vs Iteration", "平均Price Ratio vs Iteration"),
        vertical_spacing=0.12,
        horizontal_spacing=0.1,
    )

    colors = px.colors.qualitative.Set1

    for idx, r in enumerate(results):
        gamma_pct = r["gamma_pct"]
        result = r["result"]
        color = colors[idx % len(colors)]

        if hasattr(result, 'iteration_history') and result.iteration_history:
            history_df = pd.DataFrame(result.iteration_history)

            # 総マージン
            fig.add_trace(
                go.Scatter(x=history_df["iteration"], y=history_df["margin"],
                          mode="lines", name=f"γ={gamma_pct}%",
                          line=dict(color=color), legendgroup=f"g{idx}"),
                row=1, col=1
            )

            # CVR
            fig.add_trace(
                go.Scatter(x=history_df["iteration"], y=history_df["cvr"] * 100,
                          mode="lines", name=f"γ={gamma_pct}%",
                          line=dict(color=color), legendgroup=f"g{idx}",
                          showlegend=False),
                row=1, col=2
            )

            # 平均価格
            fig.add_trace(
                go.Scatter(x=history_df["iteration"], y=history_df["avg_price"],
                          mode="lines", name=f"γ={gamma_pct}%",
                          line=dict(color=color), legendgroup=f"g{idx}",
                          showlegend=False),
                row=2, col=1
            )

            # 平均Price Ratio
            fig.add_trace(
                go.Scatter(x=history_df["iteration"], y=history_df["avg_price_ratio"],
                          mode="lines", name=f"γ={gamma_pct}%",
                          line=dict(color=color), legendgroup=f"g{idx}",
                          showlegend=False),
                row=2, col=2
            )

    fig.update_layout(height=600, legend=dict(orientation="h", yanchor="bottom", y=1.02))
    fig.update_xaxes(title_text="Iteration", row=2, col=1)
    fig.update_xaxes(title_text="Iteration", row=2, col=2)
    fig.update_yaxes(title_text="Margin (¥)", row=1, col=1)
    fig.update_yaxes(title_text="CVR (%)", row=1, col=2)
    fig.update_yaxes(title_text="Price (¥)", row=2, col=1)
    fig.update_yaxes(title_text="Price Ratio", row=2, col=2)

    st.plotly_chart(fig, use_container_width=True)

    # 個々人のCVR密度分布と価格分布を並べて表示
    st.subheader("📊 個々人の分布（CVR・価格）")

    col_cvr, col_price = st.columns(2)

    # === CVR密度分布 ===
    with col_cvr:
        st.markdown("**成約確率（CVR）の分布**")
        fig_density = go.Figure()

        # 初期分布を追加（灰色）
        if results and hasattr(results[0]["result"], 'debug_info'):
            d = results[0]["result"].debug_info
            if 'initial_conversions' in d:
                fig_density.add_trace(
                    go.Histogram(
                        x=d['initial_conversions'],
                        name="初期状態",
                        opacity=0.5,
                        histnorm='probability density',
                        nbinsx=30,
                        marker_color='gray',
                    )
                )
                initial_mean = np.mean(d['initial_conversions'])
                fig_density.add_vline(
                    x=initial_mean,
                    line_dash="dot",
                    line_color="gray",
                    annotation_text=f"初期: {initial_mean*100:.1f}%",
                    annotation_position="top left",
                )

        # 各γの最適化後分布を追加
        for idx, r in enumerate(results):
            gamma_pct = r["gamma_pct"]
            result = r["result"]
            color = colors[idx % len(colors)]

            if hasattr(result, 'debug_info') and result.debug_info:
                d = result.debug_info
                if 'optimized_conversions' in d:
                    conversions = d['optimized_conversions']
                    fig_density.add_trace(
                        go.Histogram(
                            x=conversions,
                            name=f"γ={gamma_pct}%",
                            opacity=0.5,
                            histnorm='probability density',
                            nbinsx=30,
                            marker_color=color,
                        )
                    )
                    mean_cvr = np.mean(conversions)
                    fig_density.add_vline(
                        x=mean_cvr,
                        line_dash="dash",
                        line_color=color,
                        annotation_text=f"γ{gamma_pct}%: {mean_cvr*100:.1f}%",
                        annotation_position="top",
                    )

        fig_density.update_layout(
            height=450,
            xaxis_title="成約確率",
            yaxis_title="密度",
            barmode='overlay',
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5),
            margin=dict(t=60),
        )
        fig_density.update_xaxes(range=[0, 1])
        st.plotly_chart(fig_density, use_container_width=True)

    # === 価格分布 ===
    with col_price:
        st.markdown("**価格の分布**")
        fig_price = go.Figure()

        # 初期分布を追加（灰色）
        if results and hasattr(results[0]["result"], 'debug_info'):
            d = results[0]["result"].debug_info
            if 'initial_prices' in d:
                fig_price.add_trace(
                    go.Histogram(
                        x=d['initial_prices'],
                        name="初期状態",
                        opacity=0.5,
                        histnorm='probability density',
                        nbinsx=30,
                        marker_color='gray',
                    )
                )
                initial_mean_price = np.mean(d['initial_prices'])
                fig_price.add_vline(
                    x=initial_mean_price,
                    line_dash="dot",
                    line_color="gray",
                    annotation_text=f"初期: ¥{initial_mean_price:,.0f}",
                    annotation_position="top left",
                )

        # 各γの最適化後分布を追加
        for idx, r in enumerate(results):
            gamma_pct = r["gamma_pct"]
            result = r["result"]
            color = colors[idx % len(colors)]

            if hasattr(result, 'debug_info') and result.debug_info:
                d = result.debug_info
                if 'optimized_prices' in d:
                    prices = d['optimized_prices']
                    fig_price.add_trace(
                        go.Histogram(
                            x=prices,
                            name=f"γ={gamma_pct}%",
                            opacity=0.5,
                            histnorm='probability density',
                            nbinsx=30,
                            marker_color=color,
                        )
                    )
                    mean_price = np.mean(prices)
                    fig_price.add_vline(
                        x=mean_price,
                        line_dash="dash",
                        line_color=color,
                        annotation_text=f"γ{gamma_pct}%: ¥{mean_price:,.0f}",
                        annotation_position="top",
                    )

        fig_price.update_layout(
            height=450,
            xaxis_title="価格 (¥)",
            yaxis_title="密度",
            barmode='overlay',
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5),
            margin=dict(t=60),
        )
        st.plotly_chart(fig_price, use_container_width=True)

    # サマリーテーブル
    summary_data = []
    n_customers = len(st.session_state.df)

    # 初期状態を1行目に追加（参考用）
    if results and hasattr(results[0]["result"], 'debug_info'):
        first_result = results[0]["result"]
        d = first_result.debug_info
        initial_cvr = first_result.initial_volume / n_customers * 100
        initial_margin = first_result.initial_margin
        initial_avg_price = np.mean(d['initial_prices']) if 'initial_prices' in d else 0

        summary_data.append({
            "状態": "📌 初期",
            "γ目標 (%)": np.nan,
            "実績CVR (%)": initial_cvr,
            "CVR差分": np.nan,
            "評価回数": np.nan,
            "平均価格": initial_avg_price,
            "マージン": initial_margin,
            "改善率 (%)": np.nan,
        })

    for r in results:
        result = r["result"]
        n_evals = len(result.iteration_history) if hasattr(result, 'iteration_history') and result.iteration_history else 0
        actual_cvr = result.optimized_volume / n_customers * 100
        target_cvr = r["gamma_pct"]
        gap = actual_cvr - target_cvr
        satisfied = "✅" if gap >= -1 else "❌"  # 1%の許容誤差

        # 平均価格を取得
        avg_price = 0
        if hasattr(result, 'debug_info') and result.debug_info:
            d = result.debug_info
            if 'optimized_prices' in d:
                avg_price = np.mean(d['optimized_prices'])

        summary_data.append({
            "状態": satisfied,
            "γ目標 (%)": target_cvr,
            "実績CVR (%)": actual_cvr,
            "CVR差分": gap,
            "評価回数": n_evals,
            "平均価格": avg_price,
            "マージン": result.optimized_margin,
            "改善率 (%)": result.margin_improvement_pct,
        })

    summary_df = pd.DataFrame(summary_data)

    # フォーマット関数を定義（NaNを考慮）
    def fmt_float(x, fmt):
        if pd.isna(x):
            return "—"
        return fmt.format(x)

    st.dataframe(
        summary_df.style.format({
            "γ目標 (%)": lambda x: "—" if pd.isna(x) else f"{x:.0f}",
            "実績CVR (%)": lambda x: f"{x:.1f}",
            "CVR差分": lambda x: "—" if pd.isna(x) else f"{x:+.1f}",
            "評価回数": lambda x: "—" if pd.isna(x) else f"{x:.0f}",
            "平均価格": lambda x: f"¥{x:,.0f}",
            "マージン": lambda x: f"¥{x:,.0f}",
            "改善率 (%)": lambda x: "—" if pd.isna(x) else f"{x:+.1f}",
        }),
        use_container_width=True,
        hide_index=True,
    )


def _run_single_optimization(constraints: OptimizationConstraints, verbose: bool = False) -> OptimizationResult:
    """単一の最適化を実行（結果を返す）"""
    df = st.session_state.df
    ratebook = st.session_state.ratebook
    model = st.session_state.model
    features_used = st.session_state.get("features_used", [])

    pricing_engine = PricingEngine(ratebook)
    demand_model = DemandModel(
        model=model,
        feature_names=features_used,
        price_feature="price" if "price" in features_used else features_used[0],
    )

    customer_df = _reconstruct_customer_data(df, ratebook)

    if "_cost" in df.columns:
        costs = df["_cost"]
    elif "cost" in df.columns:
        costs = df["cost"]
    else:
        prices = pricing_engine.calculate_prices_batch(customer_df)
        costs = prices * 0.7

    reference_prices = None
    if "_cost" in df.columns:
        reference_prices = (df["_cost"] * 1.25).values

    # オプティマイザーバージョンを取得
    optimizer_version = st.session_state.get("_optimizer_version", "v2")

    if optimizer_version == "v2":
        # V2: trust-constr + 二段階最適化
        optimizer = RatebookOptimizerV2(
            demand_model=demand_model,
            pricing_engine=pricing_engine,
            constraints=constraints,
        )
    else:
        # V1: SLSQP
        optimizer = RatebookOptimizer(
            demand_model=demand_model,
            pricing_engine=pricing_engine,
            constraints=constraints,
        )

    result = optimizer.optimize(
        customers=customer_df,
        costs=costs,
        feature_columns=features_used,
        verbose=verbose,
        reference_prices=reference_prices,
    )

    return result


def _save_single_result_to_db(db, ratebook_id: str, result: OptimizationResult, constraints: OptimizationConstraints):
    """単一の結果をDBに保存"""
    ratebook = st.session_state.ratebook
    pricing_engine = PricingEngine(ratebook)
    initial_rates = pricing_engine.get_rate_vector().tolist()
    rate_names = pricing_engine.get_rate_names()

    db.save_optimization_run(
        ratebook_id=ratebook_id,
        result={
            "success": result.success,
            "message": result.message,
            "initial_rates": dict(zip(rate_names, initial_rates)),
            "optimized_rates": dict(zip(result.rate_names, result.optimized_rates.tolist())),
            "initial_margin": float(result.initial_margin),
            "optimized_margin": float(result.optimized_margin),
            "margin_improvement_pct": float(result.margin_improvement_pct),
            "initial_volume": float(result.initial_volume),
            "optimized_volume": float(result.optimized_volume),
            "iterations": result.iterations,
        },
        constraints=vars(constraints),
    )


def _render_current_state():
    """現在の状態（最適化前）を表示 - レートブック価格ベース"""
    st.markdown("**現在の状態（レートブック価格ベース）**")

    df = st.session_state.df
    ratebook = st.session_state.ratebook
    model = st.session_state.model
    features_used = st.session_state.get("features_used", [])

    # デバッグ情報
    use_price_ratio = "price_ratio" in features_used

    # レートブックによる価格計算
    pricing_engine = PricingEngine(ratebook)

    # 因子列を特定（レートブックの因子名と一致する列）
    # サンプルデータは _age_group のように先頭に_が付いている
    factor_names = [f.name for f in ratebook.factors]
    available_factors = []
    for f in factor_names:
        if f in df.columns:
            available_factors.append(f)
        elif f"_{f}" in df.columns:
            available_factors.append(f"_{f}")

    if not available_factors:
        st.warning("⚠️ データにレートブックの因子に対応する列がありません")
        st.caption(f"必要な列: {factor_names}")
        st.caption(f"データの列: {list(df.columns)}")
        return

    # コストの取得
    if "_cost" in df.columns:
        costs = df["_cost"]
    elif "cost" in df.columns:
        costs = df["cost"]
    else:
        # コストがない場合はレートブック価格の70%と仮定
        customer_df = _reconstruct_customer_data(df, ratebook)
        rb_prices = pricing_engine.calculate_prices_batch(customer_df)
        costs = rb_prices * 0.7

    # レートブックからの価格を計算（最適化と同じ計算）
    customer_df = _reconstruct_customer_data(df, ratebook)
    current_prices = pricing_engine.calculate_prices_batch(customer_df)

    # 基準価格（price_ratio計算用）= cost * 1.25
    reference_prices = costs * 1.25

    # レートブック価格からのprice_ratio
    current_price_ratio = current_prices / reference_prices

    # 成約確率を予測（レートブック価格ベースのprice_ratio使用）
    demand_model = DemandModel(
        model=model,
        feature_names=features_used,
        price_feature="price" if "price" in features_used else features_used[0],
    )

    # price_ratioが特徴量の場合、レートブック価格からのprice_ratioを使用
    if "price_ratio" in features_used:
        X = current_price_ratio.values.reshape(-1, 1)
    else:
        X = df[features_used].values
    conversion_probs = demand_model.predict_conversion(X)

    # 指標計算
    expected_conversions = conversion_probs.sum()
    expected_margin = (conversion_probs * (current_prices - costs)).sum()
    avg_price = current_prices.mean()
    avg_conversion_rate = conversion_probs.mean()

    # メトリクス表示（最適化結果と同じ順番）
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("期待マージン", f"¥{expected_margin:,.0f}")

    with col2:
        st.metric("期待成約数", f"{expected_conversions:.1f}")
        st.caption(f"CVR: {avg_conversion_rate:.1%}")

    with col3:
        st.metric("平均価格", f"¥{avg_price:,.0f}")
        avg_price_ratio = current_price_ratio.mean()
        st.caption(f"Price Ratio: {avg_price_ratio:.3f}")

    with col4:
        st.metric("顧客数", f"{len(df):,}")

    # price_ratio診断情報（デバッグ用）
    if use_price_ratio and "_cost" in df.columns:
        with st.expander("📊 Price Ratio 診断"):
            # サンプルデータのprice_ratio（元データ）
            original_pr = df["price_ratio"]

            col1, col2 = st.columns(2)
            with col1:
                st.markdown("**サンプルデータのprice_ratio（学習時）**")
                st.caption(f"範囲: {original_pr.min():.3f} ~ {original_pr.max():.3f}")
                st.caption(f"平均: {original_pr.mean():.3f}")

            with col2:
                st.markdown("**レートブック価格のprice_ratio（最適化時）**")
                st.caption(f"範囲: {current_price_ratio.min():.3f} ~ {current_price_ratio.max():.3f}")
                st.caption(f"平均: {current_price_ratio.mean():.3f}")

            if current_price_ratio.max() > 1.5 or current_price_ratio.min() < 0.5:
                st.warning("⚠️ レートブック価格のprice_ratioがモデル学習範囲（0.8〜1.3）を超えています")
                st.caption("💡 レートブックのbase_priceや係数を調整してください")

    # セッションに保存
    st.session_state._opt_current_state = {
        "prices": current_prices,
        "costs": costs,
        "conversion_probs": conversion_probs,
        "expected_margin": expected_margin,
        "expected_conversions": expected_conversions,
        "price_ratio": current_price_ratio,
    }


def _reconstruct_customer_data(df: pd.DataFrame, ratebook: Ratebook) -> pd.DataFrame:
    """
    ダミー変数化されたデータから元の顧客属性を復元

    サンプルデータの場合: _age_group などの列から直接取得
    それ以外: ダミー変数から復元（age_group_middle=1 → age_group="middle"）
    """
    customer_data = {}

    for factor in ratebook.factors:
        factor_name = factor.name

        # まず _factor_name 列をチェック（サンプルデータ形式）
        if f"_{factor_name}" in df.columns:
            customer_data[factor_name] = df[f"_{factor_name}"].tolist()
            continue

        # 次に factor_name 列をチェック（元データ形式）
        if factor_name in df.columns:
            customer_data[factor_name] = df[factor_name].tolist()
            continue

        # ダミー変数から復元
        dummy_cols = [c for c in df.columns if c.startswith(f"{factor_name}_")]

        if dummy_cols:
            categories = []
            for idx in df.index:
                found = False
                for col in dummy_cols:
                    if df.loc[idx, col] == 1:
                        # カテゴリ名を抽出（factor_name_category → category）
                        cat = col[len(factor_name) + 1:]
                        categories.append(cat)
                        found = True
                        break
                if not found:
                    # drop_first=Trueの場合、全て0なら最初のカテゴリ
                    categories.append(factor.categories[0])

            customer_data[factor_name] = categories

    return pd.DataFrame(customer_data, index=df.index)


def _run_optimization(constraints: OptimizationConstraints):
    """最適化を実行"""
    with st.spinner("最適化を実行中..."):
        try:
            df = st.session_state.df
            ratebook = st.session_state.ratebook
            model = st.session_state.model
            features_used = st.session_state.get("features_used", [])

            # コンポーネント初期化
            pricing_engine = PricingEngine(ratebook)
            demand_model = DemandModel(
                model=model,
                feature_names=features_used,
                price_feature="price" if "price" in features_used else features_used[0],
            )

            # 顧客データ復元
            customer_df = _reconstruct_customer_data(df, ratebook)

            # コスト
            if "_cost" in df.columns:
                costs = df["_cost"]
            elif "cost" in df.columns:
                costs = df["cost"]
            elif "_opt_current_state" in st.session_state:
                costs = st.session_state._opt_current_state["costs"]
            else:
                prices = pricing_engine.calculate_prices_batch(customer_df)
                costs = prices * 0.7

            # オプティマイザーバージョンを取得
            optimizer_version = st.session_state.get("_optimizer_version", "v2")

            # 最適化実行
            if optimizer_version == "v2":
                optimizer = RatebookOptimizerV2(
                    demand_model=demand_model,
                    pricing_engine=pricing_engine,
                    constraints=constraints,
                )
            else:
                optimizer = RatebookOptimizer(
                    demand_model=demand_model,
                    pricing_engine=pricing_engine,
                    constraints=constraints,
                )

            # 基準価格の設定（顧客ごとの公正価格）
            # サンプルデータの場合: _cost * 1.25（元のprice_ratioと同じスケール）
            reference_prices = None
            if "_cost" in df.columns:
                reference_prices = (df["_cost"] * 1.25).values

            # デバッグモード（コンソールに詳細出力）
            debug_mode = st.session_state.get("optimizer_debug", True)

            result = optimizer.optimize(
                customers=customer_df,
                costs=costs,
                feature_columns=features_used,
                verbose=debug_mode,
                reference_prices=reference_prices,
            )

            # 結果を保存
            st.session_state.optimization_result = result
            st.session_state.optimization_constraints = constraints

            if result.success:
                st.success(f"✅ 最適化完了！マージン改善: {result.margin_improvement_pct:+.1f}%")
            else:
                st.warning(f"⚠️ 最適化が収束しませんでした: {result.message}")

            st.rerun()

        except Exception as e:
            st.error(f"最適化エラー: {type(e).__name__}: {e}")
            import traceback
            st.expander("詳細").code(traceback.format_exc())


def _render_optimization_result():
    """最適化結果を表示"""
    result: OptimizationResult = st.session_state.optimization_result

    st.subheader("📊 最適化結果")

    # サマリーメトリクス（現在の状態と同じ順番）
    n_customers = len(st.session_state.df)
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            "期待マージン",
            f"¥{result.optimized_margin:,.0f}",
            delta=f"¥{result.margin_improvement:+,.0f} ({result.margin_improvement_pct:+.1f}%)",
        )

    with col2:
        volume_change = result.optimized_volume - result.initial_volume
        volume_change_pct = volume_change / result.initial_volume * 100 if result.initial_volume > 0 else 0
        cvr_optimized = result.optimized_volume / n_customers * 100
        st.metric(
            "期待成約数",
            f"{result.optimized_volume:.1f}",
            delta=f"{volume_change:+.1f} ({volume_change_pct:+.1f}%)",
        )
        st.caption(f"CVR: {cvr_optimized:.1f}%")

    with col3:
        # 平均価格（debug_infoから取得）
        if hasattr(result, 'debug_info') and result.debug_info:
            d = result.debug_info
            if 'optimized_prices_range' in d:
                avg_price_opt = (d['optimized_prices_range'][0] + d['optimized_prices_range'][1]) / 2
                avg_pr_opt = (d['optimized_price_ratio_range'][0] + d['optimized_price_ratio_range'][1]) / 2
                st.metric("平均価格", f"¥{avg_price_opt:,.0f}")
                st.caption(f"Price Ratio: {avg_pr_opt:.3f}")
            else:
                st.metric("平均価格", "—")
        else:
            st.metric("平均価格", "—")

    with col4:
        st.metric("反復回数", f"{result.iterations:,}")
        cvr_initial = result.initial_volume / n_customers * 100
        st.caption(f"初期CVR: {cvr_initial:.1f}%")

    # デバッグ情報表示
    if hasattr(result, 'debug_info') and result.debug_info:
        with st.expander("🔍 デバッグ情報（価格・CVR診断）", expanded=True):
            d = result.debug_info

            # γ制約情報
            if d.get('volume_target') is not None:
                target_cvr = d.get('target_cvr', d['volume_target']) * 100
                actual_cvr = d.get('actual_cvr', 0) * 100
                satisfied = d.get('constraint_satisfied', False)
                violation = d.get('constraint_violation', 0) * 100

                if satisfied:
                    st.success(f"✅ ボリューム目標（γ）: {target_cvr:.0f}% 達成！ (実績: {actual_cvr:.1f}%)")
                else:
                    st.warning(f"⚠️ ボリューム目標（γ）: {target_cvr:.0f}% 未達 (実績: {actual_cvr:.1f}%, 不足: {violation:.1f}%)")

                if d.get('used_penalty_method'):
                    st.caption("📌 ペナルティ法による再最適化を実施")

                if d.get('target_infeasible'):
                    max_cvr = d.get('max_achievable_cvr', 0) * 100
                    st.error(f"❌ 制約内で達成不可能！ 最大達成可能CVR: {max_cvr:.1f}% (γ={target_cvr:.0f}%)")
                    st.caption("💡 レート変動幅を広げるか、γを下げてください")
                elif d.get('needs_price_reduction'):
                    max_cvr = d.get('max_achievable_cvr', 0) * 100
                    st.info(f"ℹ️ 初期CVR({d.get('initial_cvr', 0)*100:.1f}%)より高いγ目標 (最大達成可能: {max_cvr:.1f}%)")

            col1, col2 = st.columns(2)
            with col1:
                st.markdown("**初期状態**")
                st.caption(f"価格: ¥{d['initial_prices_range'][0]:,.0f} ~ ¥{d['initial_prices_range'][1]:,.0f}")
                st.caption(f"基準価格: ¥{d['reference_prices_range'][0]:,.0f} ~ ¥{d['reference_prices_range'][1]:,.0f}")
                st.caption(f"price_ratio: {d['initial_price_ratio_range'][0]:.3f} ~ {d['initial_price_ratio_range'][1]:.3f}")
                st.caption(f"変換確率: {d['initial_conversion_range'][0]:.3f} ~ {d['initial_conversion_range'][1]:.3f}")
            with col2:
                st.markdown("**最適化後**")
                if 'optimized_prices_range' in d:
                    st.caption(f"価格: ¥{d['optimized_prices_range'][0]:,.0f} ~ ¥{d['optimized_prices_range'][1]:,.0f}")
                    st.caption(f"price_ratio: {d['optimized_price_ratio_range'][0]:.3f} ~ {d['optimized_price_ratio_range'][1]:.3f}")
                    st.caption(f"変換確率: {d['optimized_conversion_range'][0]:.3f} ~ {d['optimized_conversion_range'][1]:.3f}")

            # 警告表示
            pr_min, pr_max = d['initial_price_ratio_range']
            if pr_min < 0.5 or pr_max > 1.5:
                st.warning(f"⚠️ price_ratioが学習範囲（0.8~1.3）から大きく外れています: {pr_min:.2f}~{pr_max:.2f}")
            conv_min, conv_max = d['initial_conversion_range']
            if conv_min < 0.01 or conv_max > 0.99:
                st.warning(f"⚠️ 変換確率が飽和（0または1に近い）しています: {conv_min:.3f}~{conv_max:.3f}")

    # イテレーション履歴のプロット
    if hasattr(result, 'iteration_history') and result.iteration_history:
        with st.expander("📈 イテレーション履歴", expanded=True):
            history_df = pd.DataFrame(result.iteration_history)

            # サンプリング（データが多い場合）
            if len(history_df) > 100:
                # 等間隔でサンプリング + 最後の点
                indices = list(range(0, len(history_df), len(history_df) // 100)) + [len(history_df) - 1]
                history_df = history_df.iloc[sorted(set(indices))]

            from plotly.subplots import make_subplots

            fig = make_subplots(
                rows=2, cols=2,
                subplot_titles=("総マージン", "CVR（平均成約率）", "平均価格", "平均Price Ratio"),
                vertical_spacing=0.12,
                horizontal_spacing=0.1,
            )

            # 総マージン
            fig.add_trace(
                go.Scatter(x=history_df["iteration"], y=history_df["margin"],
                          mode="lines", name="Margin", line=dict(color="blue")),
                row=1, col=1
            )

            # CVR
            fig.add_trace(
                go.Scatter(x=history_df["iteration"], y=history_df["cvr"] * 100,
                          mode="lines", name="CVR (%)", line=dict(color="green")),
                row=1, col=2
            )

            # 平均価格
            fig.add_trace(
                go.Scatter(x=history_df["iteration"], y=history_df["avg_price"],
                          mode="lines", name="Avg Price", line=dict(color="orange")),
                row=2, col=1
            )

            # 平均Price Ratio
            fig.add_trace(
                go.Scatter(x=history_df["iteration"], y=history_df["avg_price_ratio"],
                          mode="lines", name="Avg Price Ratio", line=dict(color="red")),
                row=2, col=2
            )

            fig.update_layout(height=500, showlegend=False)
            fig.update_xaxes(title_text="Iteration", row=2, col=1)
            fig.update_xaxes(title_text="Iteration", row=2, col=2)

            st.plotly_chart(fig, use_container_width=True)

            # 数値サマリー
            st.caption(f"総評価回数: {len(result.iteration_history)}")

            # 生データ表示
            with st.expander("📋 履歴データ（生データ）"):
                st.dataframe(
                    pd.DataFrame(result.iteration_history).style.format({
                        "margin": "{:,.0f}",
                        "cvr": "{:.4f}",
                        "avg_price": "{:,.0f}",
                        "avg_price_ratio": "{:.4f}",
                    }),
                    use_container_width=True,
                )

    # 最適化されたレート係数
    st.markdown("---")
    st.markdown("**最適化されたレート係数**")

    # V2では各因子の最初のカテゴリが基準（θ=0, rate=1.0に固定）
    # 基準カテゴリのインデックスを特定
    ratebook = st.session_state.ratebook
    pricing_engine = PricingEngine(ratebook)
    initial_rates = pricing_engine.get_rate_vector()

    # 各因子の基準カテゴリ（最初のカテゴリ）を特定
    reference_indices = set()
    idx = 0
    for factor in ratebook.factors:
        reference_indices.add(idx)  # 最初のカテゴリが基準
        idx += len(factor.categories)

    comparison_data = []
    for i, name in enumerate(result.rate_names):
        initial = initial_rates[i]
        optimized = result.optimized_rates[i]
        is_reference = i in reference_indices

        if is_reference:
            # 基準カテゴリ: θ=0に固定されるため、rate=1.0になる
            # 変化率は「基準」と表示
            change = np.nan
            status = "📌 基準"
        else:
            change = (optimized - initial) / initial * 100
            status = ""

        comparison_data.append({
            "Factor_Category": name,
            "Initial": initial,
            "Optimized": optimized,
            "Change (%)": change,
            "Status": status,
        })

    comparison_df = pd.DataFrame(comparison_data)

    # 基準カテゴリの説明
    st.caption("📌 基準カテゴリは最適化時に rate=1.0 に正規化されます（価格計算の相対基準）")

    col1, col2 = st.columns([1, 1])

    with col1:
        # テーブル表示（Status列は非表示）
        display_df = comparison_df[["Factor_Category", "Initial", "Optimized", "Change (%)"]].copy()
        st.dataframe(
            display_df.style.format({
                "Initial": "{:.3f}",
                "Optimized": "{:.3f}",
                "Change (%)": lambda x: "📌 基準" if pd.isna(x) else f"{x:+.1f}%",
            }),
            use_container_width=True,
            hide_index=True,
        )

    with col2:
        # 変化率チャート（基準カテゴリを除外）
        chart_df = comparison_df[comparison_df["Status"] == ""].copy()
        fig = px.bar(
            chart_df,
            x="Change (%)",
            y="Factor_Category",
            orientation="h",
            color="Change (%)",
            color_continuous_scale="RdBu_r",
            color_continuous_midpoint=0,
        )
        fig.update_layout(
            height=max(300, len(chart_df) * 30),
            showlegend=False,
            coloraxis_showscale=False,
            xaxis_title="Change (%)",
            yaxis_title="",
        )
        st.plotly_chart(fig, use_container_width=True)

    # アクションボタン
    st.markdown("---")
    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("📋 レートブックに適用", key="apply_optimized_rates"):
            _apply_optimized_rates(result)

    with col2:
        if st.button("💾 結果をDBに保存", key="save_optimization_result"):
            _save_optimization_result(result)

    with col3:
        if st.button("🔄 リセット", key="reset_optimization"):
            st.session_state.optimization_result = None
            st.rerun()


def _apply_optimized_rates(result: OptimizationResult):
    """最適化されたレートをレートブックに適用"""
    ratebook = st.session_state.ratebook
    pricing_engine = PricingEngine(ratebook)

    # レートを更新
    pricing_engine.set_rate_vector(result.optimized_rates)

    # バージョンをインクリメント
    ratebook.version += 1

    st.success("✅ 最適化されたレートをレートブックに適用しました")
    st.caption(f"Version: {ratebook.version}")


def _save_optimization_result(result: OptimizationResult):
    """最適化結果をDBに保存"""
    from lib import get_supabase_client
    from ratebook.lib import RatebookDB

    supabase = get_supabase_client()
    if not supabase:
        st.error("Supabase未接続")
        return

    try:
        db = RatebookDB(supabase)

        # レートブックIDを取得（なければ先に保存が必要）
        ratebook_id = st.session_state.get("ratebook_id")

        if not ratebook_id:
            st.warning("⚠️ 先にレートブックをDBに保存してください")
            return

        constraints = st.session_state.get("optimization_constraints")

        # 初期レートを取得
        ratebook = st.session_state.ratebook
        pricing_engine = PricingEngine(ratebook)
        initial_rates = pricing_engine.get_rate_vector().tolist()
        rate_names = pricing_engine.get_rate_names()

        # 保存
        run_id = db.save_optimization_run(
            ratebook_id=ratebook_id,
            result={
                "success": result.success,
                "message": result.message,
                "initial_rates": dict(zip(rate_names, initial_rates)),
                "optimized_rates": dict(zip(result.rate_names, result.optimized_rates.tolist())),
                "initial_margin": float(result.initial_margin),
                "optimized_margin": float(result.optimized_margin),
                "margin_improvement_pct": float(result.margin_improvement_pct),
                "initial_volume": float(result.initial_volume),
                "optimized_volume": float(result.optimized_volume),
                "iterations": result.iterations,
            },
            constraints=vars(constraints) if constraints else {},
        )

        if run_id:
            st.success(f"✅ 最適化結果を保存しました (ID: {run_id[:8]}...)")
        else:
            st.error("保存に失敗しました")

    except Exception as e:
        st.error(f"保存エラー: {e}")
