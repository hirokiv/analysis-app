"""
Drift Results - ドリフト検出結果の表示
"""

import streamlit as st

from ..lib import DriftReport, ColumnDriftReport, suggest_mappings
from .components import create_distribution_comparison_chart
from .workspace import apply_and_record


def render_drift_results(report: DriftReport):
    """ドリフト検出結果の表示"""
    st.divider()
    st.subheader("検出結果")

    # サマリー
    if report.alert_level == "critical":
        st.error("🔴 CRITICAL: 重大な変化が検出されました")
    elif report.alert_level == "warning":
        st.warning("🟡 WARNING: 変化が検出されました")
    else:
        st.success("🟢 OK: 大きな変化はありません")

    # メトリクス
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("分析列数", report.summary.get("columns_analyzed", 0))
    with col2:
        st.metric("問題検出列", report.summary.get("columns_with_drift", 0))
    with col3:
        st.metric("新規ラベル", report.summary.get("total_new_labels", 0))
    with col4:
        st.metric("消失ラベル", report.summary.get("total_missing_labels", 0))

    st.divider()

    # 列別詳細
    st.subheader("列別詳細")

    if report.column_reports:
        tabs = st.tabs(list(report.column_reports.keys()))
        for tab, (col, col_report) in zip(tabs, report.column_reports.items()):
            with tab:
                render_column_drift_report(col, col_report)

    # マッピング提案
    st.divider()
    st.subheader("マッピング提案")

    suggestions = suggest_mappings(report)
    if suggestions:
        for col, mappings in suggestions.items():
            st.markdown(f"**{col}**")
            for old, new in mappings.items():
                st.text(f"  {old} → {new}")

        if st.button("全てのマッピングを適用", type="primary"):
            for col, mappings in suggestions.items():
                apply_and_record("apply_mapping", col, {"mappings": mappings})
            st.success("マッピングを適用しました")
            # ドリフトレポートをクリア
            del st.session_state.drift_report
            st.rerun()
    else:
        st.info("自動提案可能なマッピングはありません")


def render_column_drift_report(column: str, report: ColumnDriftReport):
    """列単位のドリフトレポート表示"""

    # アラートレベル
    level_emoji = {"critical": "🔴", "warning": "🟡", "info": "🟢"}
    emoji = level_emoji.get(report.alert_level, "⚪")

    st.markdown(f"### {emoji} {report.alert_level.upper()}")

    if report.psi_score is not None:
        st.caption(f"PSI: {report.psi_score:.3f}")

    # アラート一覧
    if report.alerts:
        st.markdown("**検出された問題:**")
        for alert in report.alerts:
            st.markdown(f"- {alert}")

    # 新規ラベル
    if report.new_labels:
        st.markdown("**新規ラベル:**")
        st.code(", ".join(report.new_labels))

    # 消失ラベル
    if report.missing_labels:
        st.markdown("**消失ラベル:**")
        st.code(", ".join(report.missing_labels))

    # 類似ペア
    if report.similar_pairs:
        st.markdown("**表記ゆれ候補:**")
        for new_label, ref_label, score in report.similar_pairs:
            st.text(f"  {new_label} ≈ {ref_label} ({score:.0%})")

    # 分布比較グラフ
    st.markdown("**分布比較:**")
    fig = create_distribution_comparison_chart(
        report.reference_dist,
        report.current_dist,
        column
    )
    st.plotly_chart(fig, use_container_width=True)

    # 個別マッピング適用
    if report.new_labels or report.similar_pairs:
        st.markdown("**個別マッピング:**")

        col1, col2 = st.columns(2)
        with col1:
            old_val = st.selectbox(
                "変換元",
                list(report.new_labels) if report.new_labels else [],
                key=f"drift_old_{column}"
            )
        with col2:
            # 提案値をデフォルトにする
            suggested = None
            for new, ref, _ in report.similar_pairs:
                if new == old_val:
                    suggested = ref
                    break

            new_val = st.text_input(
                "変換先",
                value=suggested or "",
                key=f"drift_new_{column}"
            )

        if st.button(f"{column}のマッピングを適用", key=f"drift_apply_{column}"):
            if old_val and new_val:
                apply_and_record("apply_mapping", column, {"mappings": {old_val: new_val}})
                st.success(f"マッピングを適用: {old_val} → {new_val}")
                st.rerun()
