"""
Reports Tab - Evidently AI Reports
"""

import streamlit as st
import pandas as pd
from typing import Optional

# Evidently imports (v0.7.20+)
from evidently import Report
from evidently.presets import DataSummaryPreset, DataDriftPreset
from evidently.metrics import (
    DatasetCorrelations,
    DatasetMissingValueCount,
    RowCount,
    ColumnCount,
    ValueDrift,
)


def render_reports_tab():
    """Reports tab with Evidently AI"""
    st.header("Reports")
    st.caption("Evidently AI によるデータ品質・ドリフトレポート")

    if "cleansing_df" not in st.session_state or st.session_state.cleansing_df is None:
        st.warning("データを読み込んでください")
        return

    df = st.session_state.cleansing_df

    # Report type selection
    report_type = st.radio(
        "レポートタイプ",
        ["Data Summary", "Data Drift", "Column Analysis"],
        horizontal=True,
    )

    if report_type == "Data Summary":
        render_data_summary_report(df)
    elif report_type == "Data Drift":
        render_data_drift_report(df)
    else:
        render_column_analysis(df)


def render_data_summary_report(df: pd.DataFrame):
    """Data Summary Report"""
    st.subheader("Data Summary Report")
    st.markdown("データセットの品質サマリーを生成します")

    if st.button("レポート生成", type="primary", key="gen_summary"):
        with st.spinner("レポート生成中..."):
            try:
                report = Report(metrics=[
                    DataSummaryPreset(),
                ])
                snapshot = report.run(current_data=df, reference_data=None)

                # Display as HTML
                _display_snapshot(snapshot)

            except Exception as e:
                st.error(f"レポート生成エラー: {e}")


def render_data_drift_report(df: pd.DataFrame):
    """Data Drift Report"""
    st.subheader("Data Drift Report")

    # Reference data selection
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**現在データ**")
        st.info(f"{len(df):,} rows × {len(df.columns)} cols")

    with col2:
        st.markdown("**基準データ (Reference)**")

        ref_source = st.radio(
            "基準データソース",
            ["Uploaded Reference", "Split Current Data"],
            key="drift_ref_source_reports",
            label_visibility="collapsed",
        )

        if ref_source == "Uploaded Reference":
            if "cleansing_df_reference" in st.session_state and st.session_state.cleansing_df_reference is not None:
                df_ref = st.session_state.cleansing_df_reference
                st.success(f"{len(df_ref):,} rows × {len(df_ref.columns)} cols")
            else:
                st.warning("Drift タブで基準データを読み込んでください")
                df_ref = None
        else:
            # Split current data
            split_ratio = st.slider("Reference割合", 0.1, 0.5, 0.3, key="split_ratio")
            split_idx = int(len(df) * split_ratio)
            df_ref = df.iloc[:split_idx]
            df = df.iloc[split_idx:]
            st.info(f"Reference: {len(df_ref):,} rows, Current: {len(df):,} rows")

    if df_ref is not None:
        if st.button("Drift レポート生成", type="primary", key="gen_drift"):
            with st.spinner("レポート生成中..."):
                try:
                    # Use only common columns
                    common_cols = list(set(df.columns) & set(df_ref.columns))
                    df_current = df[common_cols]
                    df_reference = df_ref[common_cols]

                    report = Report(metrics=[DataDriftPreset()])
                    snapshot = report.run(current_data=df_current, reference_data=df_reference)

                    _display_snapshot(snapshot)

                except Exception as e:
                    st.error(f"レポート生成エラー: {e}")


def render_column_analysis(df: pd.DataFrame):
    """Column-level analysis"""
    st.subheader("Column Analysis")

    # Column selection
    columns = list(df.columns)
    selected_col = st.selectbox("分析する列", columns, key="col_analysis")

    if selected_col:
        col_data = df[selected_col]

        # Basic stats
        st.markdown("**基本統計**")
        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.metric("データ型", str(col_data.dtype))
        with col2:
            st.metric("ユニーク数", col_data.nunique())
        with col3:
            st.metric("欠損率", f"{col_data.isna().mean():.1%}")
        with col4:
            if pd.api.types.is_numeric_dtype(col_data):
                st.metric("平均", f"{col_data.mean():.2f}")
            else:
                st.metric("最頻値", str(col_data.mode().iloc[0]) if len(col_data.mode()) > 0 else "N/A")

        # Distribution
        st.markdown("**分布**")
        if pd.api.types.is_numeric_dtype(col_data):
            st.bar_chart(col_data.value_counts().sort_index().head(50))
        else:
            st.bar_chart(col_data.value_counts().head(20))

        # Drift analysis if reference exists
        if "cleansing_df_reference" in st.session_state and st.session_state.cleansing_df_reference is not None:
            df_ref = st.session_state.cleansing_df_reference

            if selected_col in df_ref.columns:
                st.markdown("**列ドリフト分析**")

                if st.button("ドリフト分析実行", key="col_drift"):
                    with st.spinner("分析中..."):
                        try:
                            report = Report(metrics=[
                                ValueDrift(column=selected_col),
                            ])
                            snapshot = report.run(
                                current_data=df[[selected_col]],
                                reference_data=df_ref[[selected_col]]
                            )
                            _display_snapshot(snapshot)

                        except Exception as e:
                            st.error(f"分析エラー: {e}")


def _display_snapshot(snapshot):
    """Display Evidently snapshot in Streamlit"""
    # Get HTML (as_iframe=False for full HTML)
    html = snapshot.get_html_str(as_iframe=False)

    # Display in iframe-like component
    st.components.v1.html(html, height=800, scrolling=True)

    # Download button
    st.download_button(
        label="HTMLレポートをダウンロード",
        data=html,
        file_name="evidently_report.html",
        mime="text/html",
    )
