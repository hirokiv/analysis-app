"""
Batch Fix - 一括修正パネル
"""

import streamlit as st
import pandas as pd

from ..lib import FixRecommender, FixRecommendation, FixRiskLevel, FixExecutor, ScanResult
from .fix_history_ui import init_fix_history, clear_scan_result


def render_batch_fix_panel(result: ScanResult):
    """一括修正パネル（プレビュー付き選択式）"""
    df = st.session_state.cleansing_df

    # 自動修正可能な問題を分類
    auto_fixable = result.get_auto_fixable_issues()

    if not auto_fixable:
        return

    # 安全な修正と確認が必要な修正を分類
    safe_issues = []
    confirm_issues = []

    for issue in auto_fixable:
        recommender = FixRecommender(df)
        recs = recommender.recommend(issue)
        safe_recs = [r for r in recs if r.risk_level == FixRiskLevel.SAFE]

        if safe_recs:
            safe_issues.append((issue, safe_recs[0]))
        elif recs:
            confirm_issues.append((issue, recs[0]))

    if not safe_issues and not confirm_issues:
        return

    st.markdown("### ✨ 一括修正")

    # 選択された修正を追跡
    if "batch_fix_selections" not in st.session_state:
        st.session_state.batch_fix_selections = {}

    # 安全な修正の選択リスト
    if safe_issues:
        with st.expander(f"🟢 修正候補: {len(safe_issues)}件", expanded=True):
            # 全選択/全解除ボタン
            col1, col2, col3 = st.columns([1, 1, 3])
            with col1:
                if st.button("全て選択", key="select_all_safe"):
                    for issue, rec in safe_issues:
                        st.session_state.batch_fix_selections[rec.fix_id] = True
                    st.rerun()
            with col2:
                if st.button("全て解除", key="deselect_all_safe"):
                    for issue, rec in safe_issues:
                        st.session_state.batch_fix_selections[rec.fix_id] = False
                    st.rerun()

            st.divider()

            # 各修正のチェックボックスとプレビュー
            for issue, rec in safe_issues:
                render_batch_fix_item(df, issue, rec)

    # 確認が必要な修正
    if confirm_issues:
        with st.expander(f"🟠 確認が必要な修正: {len(confirm_issues)}件", expanded=False):
            st.warning("これらの修正はリスクが高いため、個別に確認してください")
            for issue, rec in confirm_issues:
                st.caption(f"• `{issue.column}`: {rec.title} ({rec.risk_level.value})")

    # 選択された修正を適用
    if safe_issues:
        selected_fixes = [
            (issue, rec) for issue, rec in safe_issues
            if st.session_state.batch_fix_selections.get(rec.fix_id, False)
        ]

        st.divider()

        col1, col2, col3 = st.columns([2, 1, 2])

        with col1:
            selected_count = len(selected_fixes)
            total_changes = sum(rec.estimated_changes for _, rec in selected_fixes)
            st.markdown(f"**選択中: {selected_count}件** (推定変更: ~{total_changes:,}件)")

        with col2:
            if st.button(
                f"✓ 選択した{selected_count}件を適用",
                type="primary",
                key="apply_selected_fixes",
                disabled=(selected_count == 0)
            ):
                execute_batch_fixes(selected_fixes)
                # 選択状態をクリア
                st.session_state.batch_fix_selections = {}
                st.success(f"{selected_count}件の修正を適用しました")
                clear_scan_result()
                st.rerun()


def render_batch_fix_item(df: pd.DataFrame, issue, rec: FixRecommendation):
    """一括修正リストの各アイテムを表示"""
    fix_id = rec.fix_id

    # デフォルトは未選択
    if fix_id not in st.session_state.batch_fix_selections:
        st.session_state.batch_fix_selections[fix_id] = False

    with st.container():
        col1, col2 = st.columns([4, 1])

        with col1:
            # チェックボックス
            is_selected = st.checkbox(
                f"**{rec.title}** - `{issue.column}`",
                value=st.session_state.batch_fix_selections.get(fix_id, False),
                key=f"batch_check_{fix_id}"
            )
            st.session_state.batch_fix_selections[fix_id] = is_selected

            st.caption(rec.description)
            if rec.estimated_changes > 0:
                st.caption(f"推定変更: ~{rec.estimated_changes}件")

        with col2:
            # プレビュートグル
            preview_key = f"batch_preview_{fix_id}"
            if st.button("👁️", key=f"toggle_batch_preview_{fix_id}", help="プレビュー"):
                current = st.session_state.get(preview_key, False)
                st.session_state[preview_key] = not current
                st.rerun()

        # プレビュー表示
        if st.session_state.get(f"batch_preview_{fix_id}", False):
            try:
                executor = FixExecutor(df.copy())
                preview_df = executor.preview(rec, n_rows=5)
                if len(preview_df) > 0:
                    st.dataframe(preview_df, use_container_width=True, hide_index=True)
                else:
                    st.info("変更対象が見つかりません")
            except Exception as e:
                st.error(f"プレビューエラー: {e}")

        st.markdown("---")


def execute_batch_fixes(fix_list):
    """一括修正を実行"""
    from .workspace import apply_and_record

    init_fix_history()
    history = st.session_state.fix_history
    df = st.session_state.cleansing_df

    for issue, rec in fix_list:
        df_before = df.copy()
        executor = FixExecutor(df)
        df = executor.execute(rec)

        # 履歴に記録
        history.record(
            df_before=df_before,
            df_after=df,
            operation=rec.operation,
            column=rec.affected_column,
            params=rec.params,
            description=f"[Batch] {rec.title}"
        )

        # レシピに記録
        apply_and_record(rec.operation, rec.affected_column or "", rec.params)

    st.session_state.cleansing_df = df
