"""
Time Comparison - 時系列比較機能
"""

import streamlit as st
import pandas as pd
from typing import Optional, Tuple, List, Dict


# ============================================
# 時系列比較の設定
# ============================================
TIME_GRANULARITY_OPTIONS = {
    "そのまま (Raw)": "raw",
    "年 (Year)": "year",
    "月 (Month)": "month",
    "年月 (Year-Month)": "year_month",
    "日付 (Date)": "date",
    "日時 (DateTime)": "datetime",
    "四半期 (Quarter)": "quarter",
    "週 (Week)": "week",
}


def detect_datetime_columns(df: pd.DataFrame, include_all: bool = False) -> Tuple[List[str], List[str]]:
    """
    日付/時刻列を自動検出

    Returns:
        (recommended_cols, all_cols): 推奨列のリストと全列のリスト
    """
    recommended_cols = []
    all_cols = list(df.columns)

    # 日付らしい列名のキーワード
    date_keywords = [
        'date', 'time', 'year', 'month', 'day', 'week', 'quarter',
        '日付', '日時', '年', '月', '日', '週', '期', '年度',
        'created', 'updated', 'timestamp', 'period', 'fy', 'yyyy'
    ]

    for col in df.columns:
        is_recommended = False

        # 1. 既にdatetime型の場合
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            is_recommended = True

        # 2. 列名に日付関連キーワードが含まれる場合
        elif any(kw in col.lower() for kw in date_keywords):
            is_recommended = True

        # 3. 文字列列で日付として解析可能な場合
        elif df[col].dtype == 'object':
            sample = df[col].dropna().head(100)
            if len(sample) > 0:
                try:
                    parsed = pd.to_datetime(sample, errors='coerce')
                    # 50%以上が正常にパースできれば推奨（緩和）
                    if parsed.notna().sum() / len(sample) >= 0.5:
                        is_recommended = True
                except:
                    pass

        # 4. 数値列で年らしい値の場合（1900-2100の範囲、または月1-12）
        elif pd.api.types.is_numeric_dtype(df[col]):
            values = df[col].dropna()
            if len(values) > 0:
                # 年の範囲チェック
                if values.between(1900, 2100).mean() > 0.8:
                    is_recommended = True
                # 月の範囲チェック（1-12）
                elif values.between(1, 12).mean() > 0.9 and values.nunique() <= 12:
                    is_recommended = True
                # 四半期（1-4）
                elif values.between(1, 4).mean() > 0.9 and values.nunique() <= 4:
                    is_recommended = True

        # 5. カテゴリ列でユニーク値が少ない場合（期間を表す可能性）
        if not is_recommended and df[col].nunique() <= 50:
            # "2024", "2024-01", "Q1" などのパターン
            sample_values = df[col].dropna().astype(str).head(10).tolist()
            if any(
                str(v).isdigit() and 1900 <= int(v) <= 2100
                for v in sample_values if str(v).isdigit()
            ):
                is_recommended = True

        if is_recommended:
            recommended_cols.append(col)

    return recommended_cols, all_cols


def extract_time_period(
    df: pd.DataFrame,
    time_column: str,
    granularity: str
) -> pd.Series:
    """指定した粒度で時間期間を抽出"""
    col = df[time_column]

    # そのまま使用（raw）の場合
    if granularity == "raw":
        return col.astype(str)

    # 数値型（年など）の場合
    if pd.api.types.is_numeric_dtype(col):
        if granularity in ["year", "年"]:
            return col.astype(int).astype(str)
        elif granularity == "month":
            # 数値を月として扱う
            return col.astype(int).astype(str).str.zfill(2)
        else:
            # 数値はそのまま文字列化
            return col.astype(str)

    # datetime型に変換を試みる
    if not pd.api.types.is_datetime64_any_dtype(col):
        converted = pd.to_datetime(col, errors='coerce')
        # 変換できなかった場合はそのまま使用
        if converted.isna().all():
            return col.astype(str)
        col = converted

    if granularity == "year":
        return col.dt.year.astype(str)
    elif granularity == "month":
        return col.dt.month.astype(str).str.zfill(2)
    elif granularity == "year_month":
        return col.dt.to_period('M').astype(str)
    elif granularity == "quarter":
        return col.dt.to_period('Q').astype(str)
    elif granularity == "week":
        return col.dt.isocalendar().year.astype(str) + "-W" + col.dt.isocalendar().week.astype(str).str.zfill(2)
    elif granularity == "date":
        return col.dt.date.astype(str)
    elif granularity == "datetime":
        return col.dt.strftime('%Y-%m-%d %H:%M')
    else:
        return col.astype(str)


def split_data_by_period(
    df: pd.DataFrame,
    time_column: str,
    granularity: str,
    reference_period: str,
    current_period: str
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """データを基準期間と現在期間に分割"""
    periods = extract_time_period(df, time_column, granularity)

    df_ref = df[periods == reference_period].copy()
    df_cur = df[periods == current_period].copy()

    return df_ref, df_cur


def get_available_periods(
    df: pd.DataFrame,
    time_column: str,
    granularity: str
) -> List[str]:
    """利用可能な期間のリストを取得（ソート済み）"""
    periods = extract_time_period(df, time_column, granularity)
    unique_periods = periods.dropna().unique()
    return sorted(unique_periods)


def init_time_settings_state():
    """時系列設定のセッション状態を初期化"""
    if "drift_time_settings" not in st.session_state:
        st.session_state.drift_time_settings = {
            "enabled": False,
            "time_column": None,
            "granularity": "year_month",
            "reference_period": None,
            "current_period": None,
        }


def render_time_settings(df: pd.DataFrame) -> Optional[Dict]:
    """時系列比較設定パネル"""
    init_time_settings_state()
    settings = st.session_state.drift_time_settings

    with st.expander("📅 時系列比較設定", expanded=False):
        st.markdown("""
        同一データセット内で異なる時期のデータを比較できます。
        **例:** 2024年1月 vs 2024年12月、2023年度 vs 2024年度
        """)

        # 有効/無効切り替え
        settings["enabled"] = st.checkbox(
            "時系列比較を有効にする",
            value=settings["enabled"],
            key="drift_time_enabled",
            help="有効にすると、同一ファイル内の異なる期間を比較できます"
        )

        if not settings["enabled"]:
            st.info("有効にすると、ファイル内の時間列を使って期間比較ができます")
            return None

        # 日付列の自動検出
        recommended_cols, all_cols = detect_datetime_columns(df)

        # 全列表示オプション
        show_all_columns = st.checkbox(
            "全ての列を表示",
            value=False,
            key="drift_show_all_cols",
            help="自動検出されなかった列も選択可能にします"
        )

        if show_all_columns:
            selectable_cols = all_cols
            st.caption(f"全 {len(all_cols)} 列から選択可能")
        elif recommended_cols:
            selectable_cols = recommended_cols
            st.caption(f"推奨列: {len(recommended_cols)} 件 （全列表示で他の列も選択可）")
        else:
            selectable_cols = all_cols
            st.warning("日付/時刻列が自動検出できませんでした。任意の列を選択してください。")

        # 時間列の選択
        col1, col2 = st.columns(2)

        with col1:
            current_time_col = settings["time_column"]
            time_col_idx = selectable_cols.index(current_time_col) if current_time_col in selectable_cols else 0

            settings["time_column"] = st.selectbox(
                "時間列を選択",
                selectable_cols,
                index=time_col_idx,
                key="drift_time_column",
                help="比較の基準となる日付/時刻列を選択"
            )

        with col2:
            # 粒度の選択
            granularity_labels = list(TIME_GRANULARITY_OPTIONS.keys())
            granularity_values = list(TIME_GRANULARITY_OPTIONS.values())

            current_gran = settings["granularity"]
            gran_idx = granularity_values.index(current_gran) if current_gran in granularity_values else 2

            selected_gran_label = st.selectbox(
                "比較粒度",
                granularity_labels,
                index=gran_idx,
                key="drift_time_granularity",
                help="年、月、年月など比較する単位を選択"
            )
            settings["granularity"] = TIME_GRANULARITY_OPTIONS[selected_gran_label]

        # 利用可能な期間を取得
        if settings["time_column"]:
            try:
                available_periods = get_available_periods(
                    df,
                    settings["time_column"],
                    settings["granularity"]
                )

                if len(available_periods) < 2:
                    st.warning(f"比較可能な期間が2つ以上必要です（検出: {len(available_periods)}期間）")
                    return None

                st.markdown(f"**検出された期間:** {len(available_periods)}件")
                st.caption(f"範囲: {available_periods[0]} 〜 {available_periods[-1]}")

                # 期間選択
                col1, col2 = st.columns(2)

                with col1:
                    # デフォルトは最も古い期間
                    ref_idx = 0
                    if settings["reference_period"] in available_periods:
                        ref_idx = available_periods.index(settings["reference_period"])

                    settings["reference_period"] = st.selectbox(
                        "基準期間 (Reference)",
                        available_periods,
                        index=ref_idx,
                        key="drift_ref_period",
                        help="比較の基準となる期間（古いデータ）"
                    )

                with col2:
                    # デフォルトは最新期間
                    cur_idx = len(available_periods) - 1
                    if settings["current_period"] in available_periods:
                        cur_idx = available_periods.index(settings["current_period"])

                    settings["current_period"] = st.selectbox(
                        "比較期間 (Current)",
                        available_periods,
                        index=cur_idx,
                        key="drift_cur_period",
                        help="比較対象の期間（新しいデータ）"
                    )

                # 期間の検証
                if settings["reference_period"] == settings["current_period"]:
                    st.warning("基準期間と比較期間が同じです。異なる期間を選択してください。")
                    return None

                # プレビュー
                df_ref, df_cur = split_data_by_period(
                    df,
                    settings["time_column"],
                    settings["granularity"],
                    settings["reference_period"],
                    settings["current_period"]
                )

                st.markdown("**データ件数プレビュー:**")
                preview_col1, preview_col2 = st.columns(2)
                with preview_col1:
                    st.metric(f"基準: {settings['reference_period']}", f"{len(df_ref):,}行")
                with preview_col2:
                    st.metric(f"比較: {settings['current_period']}", f"{len(df_cur):,}行")

                return settings

            except Exception as e:
                st.error(f"期間の解析に失敗しました: {e}")
                return None

    return None
