"""
データページ: データの読み込み・前処理・Truncate
"""
import streamlit as st
import pandas as pd
import json
from datetime import datetime
from sklearn.datasets import fetch_california_housing
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from lib import (
    save_session_to_supabase,
    load_app_setting,
    save_app_setting,
    get_supabase_client,
)
from model_learning.lib import (
    apply_truncate_percentile,
    apply_truncate_manual,
    apply_dummy_encoding,
    detect_categorical_columns,
    create_histogram_comparison,
)


def render_data_page():
    """データページをレンダリング"""
    st.header("データセット")

    col1, col2 = st.columns([1, 2])

    with col1:
        if st.button("🔄 サンプルデータを読み込む", type="primary"):
            with st.spinner("読み込み中..."):
                housing = fetch_california_housing()
                df = pd.DataFrame(housing.data, columns=housing.feature_names)
                df["PRICE"] = housing.target
                st.session_state.df = df.copy()
                st.session_state.df_original = df.copy()
                st.session_state.target_name = "PRICE"
                st.session_state.truncate_history = []
                save_session_to_supabase()
            st.success(f"✅ {len(df)}行のデータを読み込みました")

    with col2:
        uploaded_file = st.file_uploader("または CSVファイルをアップロード", type=["csv"])
        if uploaded_file:
            df = pd.read_csv(uploaded_file)
            st.session_state.df = df.copy()
            st.session_state.df_original = df.copy()
            st.session_state.truncate_history = []
            if "PRICE" in df.columns:
                st.session_state.target_name = "PRICE"
            else:
                st.session_state.target_name = df.columns[-1]
            save_session_to_supabase()
            st.success(f"✅ {len(df)}行のデータを読み込みました")

    if st.session_state.df is not None:
        df = st.session_state.df
        df_original = st.session_state.df_original

        # 現在のデータ状態を表示
        is_truncated = len(df) != len(df_original)
        if is_truncated:
            _render_truncate_comparison(df, df_original)

        st.markdown("---")
        st.subheader("データプレビュー" + (" (Truncate後)" if is_truncated else ""))
        st.dataframe(df.head(100), use_container_width=True)

        st.subheader("統計情報" + (" (Truncate後)" if is_truncated else ""))
        st.dataframe(df.describe(), use_container_width=True)

        # 目的変数の選択
        _render_target_selection(df)

        # Truncate機能
        _render_truncate_section(df, df_original)

        # Truncate履歴
        _render_truncate_history()

        # カテゴリカル変数の処理
        _render_categorical_encoding(df)

        # リセットボタン
        _render_reset_button(df, df_original)


def _render_truncate_comparison(df: pd.DataFrame, df_original: pd.DataFrame):
    """Truncate前後の統計比較を表示"""
    st.info(f"📊 現在のデータ: {len(df)}行 / 元データ: {len(df_original)}行 (Truncate適用済み)")

    st.subheader("📈 Truncate前後のデータ統計比較")

    stat_tabs = st.tabs(["概要", "詳細比較"])

    with stat_tabs[0]:
        summary_data = []
        for col in df.columns:
            orig_mean = df_original[col].mean()
            curr_mean = df[col].mean()
            orig_std = df_original[col].std()
            curr_std = df[col].std()
            mean_change = ((curr_mean - orig_mean) / orig_mean * 100) if orig_mean != 0 else 0
            std_change = ((curr_std - orig_std) / orig_std * 100) if orig_std != 0 else 0

            summary_data.append({
                "変数": col,
                "元平均": f"{orig_mean:.4f}",
                "現在平均": f"{curr_mean:.4f}",
                "平均変化率": f"{mean_change:+.2f}%",
                "元標準偏差": f"{orig_std:.4f}",
                "現在標準偏差": f"{curr_std:.4f}",
                "標準偏差変化率": f"{std_change:+.2f}%"
            })

        st.dataframe(pd.DataFrame(summary_data), use_container_width=True, hide_index=True)
        st.caption(f"✅ 可視化・モデル学習では**Truncate後のデータ**（{len(df)}行）が使用されます")

    with stat_tabs[1]:
        compare_col = st.selectbox("詳細を表示する変数", df.columns.tolist(), key="stats_compare_col")

        col1, col2 = st.columns(2)
        with col1:
            st.write("**📊 元データの統計**")
            st.write(f"- 件数: {len(df_original)}")
            st.write(f"- 平均: {df_original[compare_col].mean():.6f}")
            st.write(f"- 標準偏差: {df_original[compare_col].std():.6f}")
            st.write(f"- 最小: {df_original[compare_col].min():.6f}")
            st.write(f"- 25%: {df_original[compare_col].quantile(0.25):.6f}")
            st.write(f"- 中央値: {df_original[compare_col].median():.6f}")
            st.write(f"- 75%: {df_original[compare_col].quantile(0.75):.6f}")
            st.write(f"- 最大: {df_original[compare_col].max():.6f}")

        with col2:
            st.write("**✂️ Truncate後データの統計**")
            st.write(f"- 件数: {len(df)}")
            st.write(f"- 平均: {df[compare_col].mean():.6f}")
            st.write(f"- 標準偏差: {df[compare_col].std():.6f}")
            st.write(f"- 最小: {df[compare_col].min():.6f}")
            st.write(f"- 25%: {df[compare_col].quantile(0.25):.6f}")
            st.write(f"- 中央値: {df[compare_col].median():.6f}")
            st.write(f"- 75%: {df[compare_col].quantile(0.75):.6f}")
            st.write(f"- 最大: {df[compare_col].max():.6f}")


def _render_target_selection(df: pd.DataFrame):
    """目的変数の選択セクションをレンダリング"""
    st.markdown("---")
    st.subheader("🎯 目的変数の選択")

    all_columns = list(df.columns)
    current_target = st.session_state.target_name

    if current_target not in all_columns:
        current_target = all_columns[-1]
        st.session_state.target_name = current_target

    current_idx = all_columns.index(current_target)

    col_target, col_save = st.columns([3, 1])

    with col_target:
        selected_target = st.selectbox(
            "目的変数を選択",
            all_columns,
            index=current_idx,
            key="target_selection",
            help="予測したい変数を選択してください。デフォルトでは「PRICE」または最後の列が選択されます。"
        )

    with col_save:
        st.write("")
        save_as_default = st.checkbox(
            "デフォルトとして保存",
            value=False,
            key="save_target_as_default",
            help="次回起動時もこの目的変数を使用します（Supabaseに保存）"
        )

    if selected_target != st.session_state.target_name:
        st.session_state.target_name = selected_target
        st.session_state.model = None
        st.session_state.features_used = []
        if "train_result" in st.session_state:
            del st.session_state.train_result
        save_session_to_supabase()

        if save_as_default:
            if save_app_setting("default_target_name", selected_target, "デフォルトの目的変数名"):
                st.success(f"✅ 目的変数「{selected_target}」をデフォルトとして保存しました")
            else:
                st.info(f"ℹ️ 目的変数を「{selected_target}」に変更しました（ローカルのみ）")
        else:
            st.info(f"ℹ️ 目的変数を「{selected_target}」に変更しました。モデルは再学習が必要です。")
        st.rerun()

    saved_default = load_app_setting("default_target_name", "PRICE")
    if get_supabase_client():
        st.caption(f"現在の目的変数: **{st.session_state.target_name}** / デフォルト: **{saved_default}**")
    else:
        st.caption(f"現在の目的変数: **{st.session_state.target_name}** (他の列は特徴量として使用されます)")


def _render_truncate_section(df: pd.DataFrame, df_original: pd.DataFrame):
    """Truncateセクションをレンダリング"""
    st.markdown("---")
    st.subheader("✂️ データのTruncate（外れ値処理）")

    target = st.session_state.target_name
    all_columns = list(df_original.columns)

    truncate_method = st.radio(
        "Truncate方法を選択",
        ["パーセンタイル指定", "Min/Max手動指定"],
        horizontal=True
    )

    selected_columns = st.multiselect(
        "Truncateする変数を選択",
        all_columns,
        default=[],
        key="truncate_columns"
    )

    if len(selected_columns) > 0:
        st.markdown("---")
        st.subheader("📊 Truncate前後の分布比較")

        compare_col = st.selectbox(
            "分布を表示する変数",
            selected_columns,
            key="compare_distribution"
        )

        if truncate_method == "パーセンタイル指定":
            _render_percentile_truncate(df_original, selected_columns, compare_col)
        else:
            _render_manual_truncate(df_original, selected_columns, compare_col)


def _render_percentile_truncate(df_original: pd.DataFrame, selected_columns: list, compare_col: str):
    """パーセンタイルによるTruncateをレンダリング"""
    col_lower, col_upper = st.columns(2)
    with col_lower:
        lower_percentile = st.number_input(
            "下限パーセンタイル (%)",
            min_value=0.0,
            max_value=49.0,
            value=1.0,
            step=0.5
        )
    with col_upper:
        upper_percentile = st.number_input(
            "上限パーセンタイル (%)",
            min_value=51.0,
            max_value=100.0,
            value=99.0,
            step=0.5
        )

    # 分布比較グラフ
    lower_val = df_original[compare_col].quantile(lower_percentile / 100)
    upper_val = df_original[compare_col].quantile(upper_percentile / 100)

    fig = make_subplots(rows=1, cols=2, subplot_titles=("Truncate前", "Truncate後"))

    fig.add_trace(
        go.Histogram(x=df_original[compare_col], name="元データ", marker_color="#3b82f6", opacity=0.7),
        row=1, col=1
    )
    fig.add_vline(x=lower_val, line_dash="dash", line_color="red", row=1, col=1)
    fig.add_vline(x=upper_val, line_dash="dash", line_color="red", row=1, col=1)

    truncated_data = df_original[
        (df_original[compare_col] >= lower_val) & (df_original[compare_col] <= upper_val)
    ][compare_col]
    fig.add_trace(
        go.Histogram(x=truncated_data, name="Truncate後", marker_color="#22c55e", opacity=0.7),
        row=1, col=2
    )

    fig.update_layout(height=350, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

    # 統計比較
    stat_col1, stat_col2 = st.columns(2)
    with stat_col1:
        st.caption(f"**元データ統計** ({compare_col})")
        st.write(f"- 件数: {len(df_original[compare_col])}")
        st.write(f"- 平均: {df_original[compare_col].mean():.4f}")
        st.write(f"- 標準偏差: {df_original[compare_col].std():.4f}")
        st.write(f"- 最小: {df_original[compare_col].min():.4f}")
        st.write(f"- 最大: {df_original[compare_col].max():.4f}")
    with stat_col2:
        st.caption(f"**Truncate後統計** ({compare_col})")
        st.write(f"- 件数: {len(truncated_data)}")
        st.write(f"- 平均: {truncated_data.mean():.4f}")
        st.write(f"- 標準偏差: {truncated_data.std():.4f}")
        st.write(f"- 最小: {truncated_data.min():.4f}")
        st.write(f"- 最大: {truncated_data.max():.4f}")

    # プレビュー表示
    st.markdown("---")
    st.write("**全変数のTruncate範囲:**")
    preview_data = []
    for col in selected_columns:
        original_min = df_original[col].min()
        original_max = df_original[col].max()
        new_min = df_original[col].quantile(lower_percentile / 100)
        new_max = df_original[col].quantile(upper_percentile / 100)
        removed_count = ((df_original[col] < new_min) | (df_original[col] > new_max)).sum()
        preview_data.append({
            "変数": col,
            "元の範囲": f"{original_min:.4f} ~ {original_max:.4f}",
            f"新しい範囲 ({lower_percentile}%-{upper_percentile}%)": f"{new_min:.4f} ~ {new_max:.4f}",
            "除外行数": removed_count
        })
    st.dataframe(pd.DataFrame(preview_data), use_container_width=True, hide_index=True)

    if st.button("🔧 パーセンタイルでTruncate適用", type="primary"):
        df_truncated, truncate_info = apply_truncate_percentile(
            df_original, selected_columns, lower_percentile, upper_percentile
        )
        st.session_state.df = df_truncated
        st.session_state.truncate_history.append(truncate_info)
        save_session_to_supabase()
        st.success(f"✅ Truncate完了: {truncate_info['rows_removed']}行を除外 ({len(df_truncated)}行残り)")
        st.rerun()


def _render_manual_truncate(df_original: pd.DataFrame, selected_columns: list, compare_col: str):
    """手動Min/Max指定によるTruncateをレンダリング"""
    st.write("**各変数のMin/Maxを指定:**")

    truncate_ranges = {}
    for col in selected_columns:
        st.write(f"**{col}**")
        col_min, col_max, col_info = st.columns([1, 1, 1])

        original_min = float(df_original[col].min())
        original_max = float(df_original[col].max())

        with col_min:
            new_min = st.number_input(
                f"最小値",
                value=original_min,
                key=f"min_{col}"
            )
        with col_max:
            new_max = st.number_input(
                f"最大値",
                value=original_max,
                key=f"max_{col}"
            )
        with col_info:
            st.caption(f"元の範囲: {original_min:.4f} ~ {original_max:.4f}")
            removed = ((df_original[col] < new_min) | (df_original[col] > new_max)).sum()
            st.caption(f"除外される行数: {removed}")

        truncate_ranges[col] = (new_min, new_max)

    # 分布比較グラフ
    lower_val = truncate_ranges[compare_col][0]
    upper_val = truncate_ranges[compare_col][1]

    fig = make_subplots(rows=1, cols=2, subplot_titles=("Truncate前", "Truncate後"))

    fig.add_trace(
        go.Histogram(x=df_original[compare_col], name="元データ", marker_color="#3b82f6", opacity=0.7),
        row=1, col=1
    )
    fig.add_vline(x=lower_val, line_dash="dash", line_color="red", row=1, col=1)
    fig.add_vline(x=upper_val, line_dash="dash", line_color="red", row=1, col=1)

    truncated_data = df_original[
        (df_original[compare_col] >= lower_val) & (df_original[compare_col] <= upper_val)
    ][compare_col]
    fig.add_trace(
        go.Histogram(x=truncated_data, name="Truncate後", marker_color="#22c55e", opacity=0.7),
        row=1, col=2
    )

    fig.update_layout(height=350, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

    if st.button("🔧 Min/MaxでTruncate適用", type="primary"):
        df_truncated, truncate_info = apply_truncate_manual(df_original, truncate_ranges)
        st.session_state.df = df_truncated
        st.session_state.truncate_history.append(truncate_info)
        save_session_to_supabase()
        st.success(f"✅ Truncate完了: {truncate_info['rows_removed']}行を除外 ({len(df_truncated)}行残り)")
        st.rerun()


def _render_truncate_history():
    """Truncate履歴をレンダリング"""
    if len(st.session_state.truncate_history) > 0:
        st.markdown("---")
        st.subheader("📜 Truncate履歴")

        for i, history in enumerate(st.session_state.truncate_history):
            with st.expander(f"Truncate #{i+1} - {history['timestamp'][:19]}"):
                st.write(f"**方法**: {'パーセンタイル' if history['method'] == 'percentile' else 'Min/Max指定'}")
                if history['method'] == 'percentile':
                    st.write(f"**範囲**: {history['lower_percentile']}% ~ {history['upper_percentile']}%")
                st.write(f"**行数**: {history['rows_before']} → {history['rows_after']} ({history['rows_removed']}行除外)")

                st.write("**変数ごとの設定:**")
                history_df = pd.DataFrame([
                    {
                        "変数": col,
                        "元の範囲": f"{info['original_min']:.4f} ~ {info['original_max']:.4f}",
                        "Truncate範囲": f"{info['lower_value']:.4f} ~ {info['upper_value']:.4f}"
                    }
                    for col, info in history['columns'].items()
                ])
                st.dataframe(history_df, use_container_width=True, hide_index=True)

                st.download_button(
                    "📥 JSONでダウンロード",
                    data=json.dumps(history, indent=2, ensure_ascii=False),
                    file_name=f"truncate_config_{i+1}.json",
                    mime="application/json"
                )


def _render_categorical_encoding(df: pd.DataFrame):
    """カテゴリカル変数のエンコーディングセクションをレンダリング"""
    st.markdown("---")
    st.subheader("🏷️ カテゴリカル変数の処理")

    target = st.session_state.target_name
    categorical_cols, low_cardinality_numeric = detect_categorical_columns(df, target)

    if len(categorical_cols) > 0 or len(low_cardinality_numeric) > 0:
        st.caption("カテゴリカル変数をダミー変数（One-Hot Encoding）に変換します")

        col_cat1, col_cat2 = st.columns(2)
        with col_cat1:
            if categorical_cols:
                st.info(f"🔤 文字列型: {', '.join(categorical_cols)}")
            else:
                st.caption("文字列型の列はありません")
        with col_cat2:
            if low_cardinality_numeric:
                st.info(f"🔢 低カーディナリティ数値: {', '.join(low_cardinality_numeric)}")
            else:
                st.caption("低カーディナリティの数値列はありません")

        all_categorical_candidates = categorical_cols + low_cardinality_numeric
        selected_for_dummy = st.multiselect(
            "ダミー変数化する列を選択",
            all_categorical_candidates,
            default=categorical_cols,
            key="dummy_columns"
        )

        if len(selected_for_dummy) > 0:
            col_opt1, col_opt2 = st.columns(2)
            with col_opt1:
                drop_first = st.checkbox(
                    "最初のカテゴリを削除 (drop_first)",
                    value=True,
                    help="多重共線性を避けるため、各変数の最初のカテゴリを削除します（推奨）"
                )
            with col_opt2:
                prefix_sep = st.text_input(
                    "プレフィックス区切り文字",
                    value="_",
                    max_chars=3,
                    help="例: 'Color_Red', 'Color_Blue'"
                )

            # プレビュー
            with st.expander("📋 変換プレビュー", expanded=True):
                preview_info = []
                for col in selected_for_dummy:
                    unique_vals = df[col].unique()
                    n_unique = len(unique_vals)
                    n_dummies = n_unique - 1 if drop_first else n_unique
                    sample_vals = list(unique_vals[:5])
                    if len(unique_vals) > 5:
                        sample_vals_str = ", ".join(map(str, sample_vals)) + f"... (+{len(unique_vals)-5})"
                    else:
                        sample_vals_str = ", ".join(map(str, sample_vals))
                    preview_info.append({
                        "列名": col,
                        "ユニーク数": n_unique,
                        "生成されるダミー数": n_dummies,
                        "サンプル値": sample_vals_str
                    })
                st.dataframe(pd.DataFrame(preview_info), use_container_width=True, hide_index=True)

                current_cols = len(df.columns)
                removed_cols = len(selected_for_dummy)
                added_cols = sum(
                    df[col].nunique() - (1 if drop_first else 0)
                    for col in selected_for_dummy
                )
                new_cols = current_cols - removed_cols + added_cols
                st.caption(f"列数: {current_cols} → {new_cols} (元の{removed_cols}列を削除、{added_cols}列を追加)")

            if st.button("🔄 ダミー変数化を適用", type="primary", key="apply_dummy"):
                try:
                    df_encoded = apply_dummy_encoding(df, selected_for_dummy, drop_first, prefix_sep)
                    df_original_encoded = apply_dummy_encoding(
                        st.session_state.df_original, selected_for_dummy, drop_first, prefix_sep
                    )
                    st.session_state.df = df_encoded
                    st.session_state.df_original = df_original_encoded
                    st.session_state.model = None
                    st.session_state.features_used = []
                    if "train_result" in st.session_state:
                        del st.session_state.train_result
                    save_session_to_supabase()
                    st.success(f"✅ {len(selected_for_dummy)}列をダミー変数化しました（{added_cols}列追加）")
                    st.rerun()
                except Exception as e:
                    st.error(f"❌ ダミー変数化に失敗しました: {e}")
    else:
        st.caption("✅ すべての列が数値型です。ダミー変数化は不要です。")


def _render_reset_button(df: pd.DataFrame, df_original: pd.DataFrame):
    """リセットボタンをレンダリング"""
    if st.session_state.df is not None and st.session_state.df_original is not None:
        if len(df) != len(df_original) or len(df.columns) != len(df_original.columns):
            st.markdown("---")
            if st.button("🔄 元のデータに戻す"):
                st.session_state.df = st.session_state.df_original.copy()
                st.session_state.truncate_history = []
                save_session_to_supabase()
                st.success("✅ 元のデータに戻しました")
                st.rerun()
