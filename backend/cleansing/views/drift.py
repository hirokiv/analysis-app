"""
Drift タブ - ドリフト検出

分割されたモジュール:
- time_comparison.py: 時系列比較機能
- threshold_settings.py: しきい値設定
- drift_results.py: 結果表示
"""

import streamlit as st
import pandas as pd

from ..lib import DriftDetector
from .time_comparison import render_time_settings, split_data_by_period
from .threshold_settings import init_threshold_state, render_threshold_settings
from .drift_results import render_drift_results


def render_drift_tab():
    """Drift タブの描画"""
    st.header("Drift Detection")

    # データ確認
    if "cleansing_df" not in st.session_state or st.session_state.cleansing_df is None:
        st.warning("データを読み込んでください")
        return

    df_main = st.session_state.cleansing_df

    # しきい値の初期化
    init_threshold_state()

    # 設定パネル
    render_threshold_settings()

    st.divider()

    # 時系列比較設定
    time_settings = render_time_settings(df_main)

    st.divider()

    # データ選択（モードによって分岐）
    st.subheader("データ選択")

    if time_settings and time_settings["enabled"]:
        # === 時系列比較モード ===
        st.info(f"📅 時系列比較モード: **{time_settings['reference_period']}** vs **{time_settings['current_period']}**")

        # データを期間で分割
        df_ref, df_cur = split_data_by_period(
            df_main,
            time_settings["time_column"],
            time_settings["granularity"],
            time_settings["reference_period"],
            time_settings["current_period"]
        )

        col1, col2 = st.columns(2)
        with col1:
            st.markdown(f"**基準期間: {time_settings['reference_period']}**")
            st.success(f"✓ {len(df_ref):,}行 × {len(df_ref.columns)}列")

        with col2:
            st.markdown(f"**比較期間: {time_settings['current_period']}**")
            st.success(f"✓ {len(df_cur):,}行 × {len(df_cur.columns)}列")

    else:
        # === 従来モード（別ファイル比較） ===
        col1, col2 = st.columns(2)

        with col1:
            st.markdown("**現在データ**")
            df_cur = df_main
            st.success(f"✓ {len(df_cur):,}行 × {len(df_cur.columns)}列")

        with col2:
            st.markdown("**基準データ (Reference)**")

            # 基準データの読み込み方法
            ref_source = st.radio(
                "基準データソース",
                ["ファイルアップロード", "サンプルデータ (2024年)"],
                key="drift_ref_source",
                horizontal=True,
                label_visibility="collapsed"
            )

            if ref_source == "ファイルアップロード":
                ref_file = st.file_uploader("基準データをアップロード", type=["csv"], key="drift_ref_file")
                if ref_file:
                    st.session_state.cleansing_df_reference = pd.read_csv(ref_file)

            else:
                if st.button("サンプル基準データを生成"):
                    from ..lib import generate_sample_data
                    df_2024, _ = generate_sample_data()
                    st.session_state.cleansing_df_reference = df_2024

            if "cleansing_df_reference" in st.session_state and st.session_state.cleansing_df_reference is not None:
                df_ref = st.session_state.cleansing_df_reference
                st.success(f"✓ {len(df_ref):,}行 × {len(df_ref.columns)}列")
            else:
                st.warning("未読み込み")
                st.info("基準データを読み込むか、時系列比較を有効にしてください")
                return

    # 共通列を取得（時間列は除外）
    common_cols = list(set(df_ref.columns) & set(df_cur.columns))

    # 時系列比較モードの場合、時間列を除外
    if time_settings and time_settings["enabled"] and time_settings["time_column"]:
        common_cols = [c for c in common_cols if c != time_settings["time_column"]]

    categorical_cols = [c for c in common_cols if df_cur[c].dtype == 'object' or df_cur[c].nunique() < 20]

    if not categorical_cols:
        st.warning("比較可能なカテゴリ列がありません")
        return

    # 検出対象列の選択
    selected_cols = st.multiselect(
        "検出対象列",
        categorical_cols,
        default=categorical_cols[:5],
        key="drift_cols"
    )

    if st.button("ドリフト検出を実行", type="primary"):
        with st.spinner("分析中..."):
            # ユーザー設定のしきい値を適用
            thresholds = st.session_state.drift_thresholds
            detector = DriftDetector(df_ref, df_cur)
            detector.PSI_WARNING = thresholds["psi_warning"]
            detector.PSI_CRITICAL = thresholds["psi_critical"]
            detector.SIMILARITY_THRESHOLD = thresholds["similarity_threshold"]

            report = detector.detect_all(columns=selected_cols)
            st.session_state.drift_report = report

    # 結果表示
    if "drift_report" in st.session_state:
        render_drift_results(st.session_state.drift_report)
