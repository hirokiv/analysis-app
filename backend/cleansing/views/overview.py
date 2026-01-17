"""
Overview タブ - データプロファイリング

分割されたモジュール:
- charts.py: グラフ描画関数
- fix_history_ui.py: 修正履歴のUI
- batch_fix.py: 一括修正パネル
- issue_cards.py: 問題カードと修正オプション
"""

import streamlit as st
import pandas as pd

from .components import create_column_stats, render_data_quality_metrics
from ..lib import IssueAnalyzer, IssueSeverity, ScanResult

# 分割されたモジュールからインポート
from .fix_history_ui import render_undo_redo_panel, render_fix_history_panel
from .batch_fix import render_batch_fix_panel
from .issue_cards import render_issue_card


def render_issue_scanner():
    """データ品質スキャンセクション"""
    st.subheader("🔍 データ品質スキャン")

    # アンドゥ/リドゥパネル
    render_undo_redo_panel()

    df = st.session_state.cleansing_df
    df_ref = st.session_state.get("cleansing_df_reference")

    col1, col2 = st.columns([3, 1])

    with col1:
        st.markdown("""
        全8種類の品質問題を自動検出します。
        基準データがある場合は、ラベル混乱・分布変化も検出できます。
        """)

    with col2:
        has_reference = df_ref is not None
        ref_status = "✅ 基準データあり" if has_reference else "⚠️ 基準データなし"
        st.caption(ref_status)

    # スキャン実行ボタン
    if st.button("🔍 スキャン実行", type="primary", key="run_issue_scan"):
        with st.spinner("スキャン中..."):
            analyzer = IssueAnalyzer(df, df_ref)
            result = analyzer.scan_all()
            st.session_state.scan_result = result

    # 結果表示
    if "scan_result" in st.session_state and st.session_state.scan_result:
        render_scan_results(st.session_state.scan_result)


def render_scan_results(result: ScanResult):
    """スキャン結果の表示"""

    # サマリーメトリクス
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        if result.critical_count > 0:
            st.metric("🔴 Critical", result.critical_count)
        else:
            st.metric("🔴 Critical", 0)

    with col2:
        if result.warning_count > 0:
            st.metric("🟡 Warning", result.warning_count)
        else:
            st.metric("🟡 Warning", 0)

    with col3:
        st.metric("🟢 Info", result.info_count)

    with col4:
        st.metric("⏱️ スキャン時間", f"{result.scan_time_ms:.0f}ms")

    if result.total_issues == 0:
        st.success("✨ 問題は検出されませんでした")
        render_fix_history_panel()
        return

    # 一括修正サマリーパネル
    render_batch_fix_panel(result)

    st.divider()

    # 修正履歴
    render_fix_history_panel()

    st.divider()

    # 問題リスト
    st.markdown("### 検出された問題")

    # Critical issues first
    critical_issues = result.get_issues_by_severity(IssueSeverity.CRITICAL)
    warning_issues = result.get_issues_by_severity(IssueSeverity.WARNING)
    info_issues = result.get_issues_by_severity(IssueSeverity.INFO)

    for issue in critical_issues:
        render_issue_card(issue, "🔴")

    for issue in warning_issues:
        render_issue_card(issue, "🟡")

    for issue in info_issues:
        render_issue_card(issue, "🟢")


def render_overview_tab():
    """Overview タブの描画"""
    st.header("Overview")

    if "cleansing_df" not in st.session_state or st.session_state.cleansing_df is None:
        st.info("データを読み込んでください")
        return

    df = st.session_state.cleansing_df

    # データ品質スキャン（新規）
    render_issue_scanner()

    st.divider()

    # 基本情報
    st.subheader("基本情報")
    render_data_quality_metrics(df)

    st.divider()

    # データ品質サマリー
    st.subheader("データ品質")

    missing_rate = df.isnull().mean().mean() * 100
    duplicate_rate = df.duplicated().mean() * 100

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**欠損率**")
        st.progress(min(missing_rate / 100, 1.0))
        st.caption(f"{missing_rate:.1f}%")

    with col2:
        st.markdown("**重複行**")
        st.progress(min(duplicate_rate / 100, 1.0))
        st.caption(f"{duplicate_rate:.1f}%")

    st.divider()

    # 列別統計
    st.subheader("列別統計")
    stats_df = create_column_stats(df)
    st.dataframe(stats_df, use_container_width=True, hide_index=True)

    st.divider()

    # カテゴリ変数の分布
    st.subheader("カテゴリ変数の分布")

    categorical_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()

    if categorical_cols:
        selected_col = st.selectbox("カラムを選択", categorical_cols)

        if selected_col:
            value_counts = df[selected_col].value_counts()

            col1, col2 = st.columns([2, 1])

            with col1:
                st.bar_chart(value_counts)

            with col2:
                st.dataframe(
                    value_counts.reset_index().rename(
                        columns={"index": "値", selected_col: "件数"}
                    ),
                    hide_index=True
                )
    else:
        st.info("カテゴリ変数がありません")

    st.divider()

    # 詳細プロファイリング（オプション）
    st.subheader("詳細プロファイリング")

    if st.button("ydata-profiling レポートを生成", type="secondary"):
        try:
            with st.spinner("分析中... (大規模データの場合は時間がかかります)"):
                from ydata_profiling import ProfileReport

                # ミニマルモードで高速化
                profile = ProfileReport(
                    df,
                    minimal=True,
                    title="Data Profile Report",
                    explorative=True
                )

                # HTMLとして表示
                st.components.v1.html(
                    profile.to_html(),
                    height=800,
                    scrolling=True
                )

        except ImportError:
            st.warning("ydata-profiling がインストールされていません")
            st.code("pip install ydata-profiling")
        except Exception as e:
            st.error(f"プロファイリングエラー: {e}")
