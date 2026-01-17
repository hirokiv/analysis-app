"""
Fix History UI - 修正履歴のUI表示
"""

import streamlit as st
from ..lib import FixHistory


def init_fix_history():
    """修正履歴の初期化"""
    if "fix_history" not in st.session_state:
        st.session_state.fix_history = FixHistory()


def clear_scan_result():
    """スキャン結果をクリア"""
    if "scan_result" in st.session_state:
        del st.session_state.scan_result


def render_undo_redo_panel():
    """アンドゥ/リドゥパネル"""
    init_fix_history()
    history = st.session_state.fix_history

    summary = history.get_summary()

    if summary["total_operations"] == 0:
        return

    col1, col2, col3, col4 = st.columns([1, 1, 2, 2])

    with col1:
        # アンドゥボタン
        undo_disabled = not history.can_undo()
        if st.button("↩️ 元に戻す", disabled=undo_disabled, key="undo_btn"):
            df = st.session_state.cleansing_df
            new_df = history.undo(df)
            if new_df is not None:
                st.session_state.cleansing_df = new_df
                clear_scan_result()
                st.rerun()

    with col2:
        # リドゥボタン
        redo_disabled = not history.can_redo()
        if st.button("↪️ やり直す", disabled=redo_disabled, key="redo_btn"):
            new_df = history.redo()
            if new_df is not None:
                st.session_state.cleansing_df = new_df
                clear_scan_result()
                st.rerun()

    with col3:
        st.caption(f"操作: {summary['current_position']}/{summary['total_history']}")

    with col4:
        if st.button("🗑️ 履歴クリア", key="clear_history_btn"):
            history.clear()
            st.rerun()


def render_fix_history_panel():
    """修正履歴パネル"""
    init_fix_history()
    history = st.session_state.fix_history

    entries = history.get_recent_entries(10)

    if not entries:
        return

    with st.expander("📜 修正履歴", expanded=False):
        for i, entry in enumerate(reversed(entries)):
            col1, col2, col3 = st.columns([2, 3, 1])

            with col1:
                st.caption(entry.timestamp.strftime("%H:%M:%S"))

            with col2:
                st.markdown(f"**{entry.operation}** - `{entry.column}`")

            with col3:
                st.caption(f"{entry.affected_rows}行")
