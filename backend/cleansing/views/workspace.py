"""
Workspace タブ - データ変換操作
"""

import streamlit as st
import pandas as pd
from ..lib import TransformEngine, RecipeManager, format_step_description
from .components import show_affected_preview


def init_workspace_state():
    """Workspace用のセッション状態を初期化"""
    if "recipe_manager" not in st.session_state:
        st.session_state.recipe_manager = RecipeManager()
    if "transform_engine" not in st.session_state:
        st.session_state.transform_engine = TransformEngine()
    if "df_history" not in st.session_state:
        st.session_state.df_history = []


def apply_and_record(action: str, column: str, params: dict):
    """変換を適用してレシピに記録"""
    df = st.session_state.cleansing_df

    # Undo用に現在の状態を保存
    st.session_state.df_history.append(df.copy())

    # ステップ作成
    step = {
        "action": action,
        "column": column,
        "params": params
    }

    # 変換適用
    engine = st.session_state.transform_engine
    df_new, affected = engine.apply_step(df, step)

    # 状態更新
    st.session_state.cleansing_df = df_new
    st.session_state.recipe_manager.add_step(action, column, params)

    return affected


def undo_last():
    """最後の操作をUndo"""
    if st.session_state.df_history:
        st.session_state.cleansing_df = st.session_state.df_history.pop()
        if st.session_state.recipe_manager.steps:
            st.session_state.recipe_manager.pop()
        return True
    return False


def render_workspace_tab():
    """Workspace タブの描画"""
    st.header("Workspace")

    init_workspace_state()

    if "cleansing_df" not in st.session_state or st.session_state.cleansing_df is None:
        st.info("データを読み込んでください")
        return

    df = st.session_state.cleansing_df

    # Undo ボタン
    col1, col2, col3 = st.columns([1, 1, 8])
    with col1:
        undo_disabled = not st.session_state.df_history
        if st.button("↩ Undo", disabled=undo_disabled):
            undo_last()
            st.rerun()

    with col2:
        steps_count = len(st.session_state.recipe_manager.steps)
        st.caption(f"操作数: {steps_count}")

    st.divider()

    # 変換パネル
    with st.expander("変換操作", expanded=True):
        render_transform_panel(df)

    st.divider()

    # データグリッド
    st.subheader("データプレビュー")
    render_data_grid(df)

    st.divider()

    # レシピ履歴
    st.subheader("変換履歴（レシピ）")
    render_recipe_history()


def render_transform_panel(df: pd.DataFrame):
    """変換操作パネル"""
    action = st.selectbox(
        "操作を選択",
        [
            "値の置換 (Replace)",
            "欠損値埋め (FillNA)",
            "マッピング適用 (Mapping)",
            "列削除 (Drop)",
            "型変換 (Cast)",
            "空白除去 (Trim)",
        ]
    )

    if action == "値の置換 (Replace)":
        render_replace_panel(df)

    elif action == "欠損値埋め (FillNA)":
        render_fillna_panel(df)

    elif action == "マッピング適用 (Mapping)":
        render_mapping_panel(df)

    elif action == "列削除 (Drop)":
        render_drop_panel(df)

    elif action == "型変換 (Cast)":
        render_cast_panel(df)

    elif action == "空白除去 (Trim)":
        render_trim_panel(df)


def render_replace_panel(df: pd.DataFrame):
    """値の置換パネル"""
    col = st.selectbox("対象列", df.columns, key="replace_col")

    if col:
        unique_vals = df[col].dropna().unique()[:50]

        col1, col2 = st.columns(2)
        with col1:
            old_val = st.selectbox("元の値", unique_vals, key="replace_old")
        with col2:
            new_val = st.text_input("新しい値", key="replace_new")

        if old_val is not None:
            affected = (df[col] == old_val).sum()
            show_affected_preview(affected)

        if st.button("適用", type="primary", key="replace_apply"):
            if new_val:
                affected = apply_and_record("replace", col, {"old": old_val, "new": new_val})
                st.success(f"置換完了: {affected}行を更新しました")
                st.rerun()
            else:
                st.warning("新しい値を入力してください")


def render_fillna_panel(df: pd.DataFrame):
    """欠損値埋めパネル"""
    # 欠損がある列のみ表示
    cols_with_null = [c for c in df.columns if df[c].isnull().any()]

    if not cols_with_null:
        st.success("欠損値はありません")
        return

    col = st.selectbox("対象列", cols_with_null, key="fillna_col")

    method = st.selectbox(
        "方法",
        ["固定値", "平均値", "中央値", "最頻値", "前方埋め", "後方埋め"],
        key="fillna_method"
    )

    params = {}
    if method == "固定値":
        fill_value = st.text_input("埋める値", key="fillna_value")
        params = {"method": "value", "value": fill_value}
    else:
        method_map = {
            "平均値": "mean",
            "中央値": "median",
            "最頻値": "mode",
            "前方埋め": "ffill",
            "後方埋め": "bfill"
        }
        params = {"method": method_map[method]}

    null_count = df[col].isnull().sum()
    show_affected_preview(null_count)

    if st.button("適用", type="primary", key="fillna_apply"):
        if method == "固定値" and not params.get("value"):
            st.warning("埋める値を入力してください")
        else:
            apply_and_record("fillna", col, params)
            st.success(f"欠損値埋め完了")
            st.rerun()


def render_mapping_panel(df: pd.DataFrame):
    """マッピング適用パネル"""
    col = st.selectbox("対象列", df.columns, key="mapping_col")

    st.markdown("**マッピング定義** (1行に1つ: `元の値 -> 新しい値`)")
    mapping_text = st.text_area(
        "マッピング",
        placeholder="sp -> Mobile\nPC -> Desktop",
        key="mapping_text",
        height=100
    )

    mappings = {}
    if mapping_text:
        for line in mapping_text.strip().split("\n"):
            if "->" in line:
                parts = line.split("->")
                if len(parts) == 2:
                    old = parts[0].strip()
                    new = parts[1].strip()
                    if old and new:
                        mappings[old] = new

    if mappings:
        st.json(mappings)
        affected = df[col].isin(mappings.keys()).sum()
        show_affected_preview(affected)

        if st.button("適用", type="primary", key="mapping_apply"):
            apply_and_record("apply_mapping", col, {"mappings": mappings})
            st.success(f"マッピング適用完了")
            st.rerun()


def render_drop_panel(df: pd.DataFrame):
    """列削除パネル"""
    cols = st.multiselect("削除する列", df.columns, key="drop_cols")

    if cols:
        st.warning(f"{len(cols)}列を削除します: {', '.join(cols)}")

        if st.button("適用", type="primary", key="drop_apply"):
            apply_and_record("drop_column", None, {"columns": cols})
            st.success(f"列削除完了")
            st.rerun()


def render_cast_panel(df: pd.DataFrame):
    """型変換パネル"""
    col = st.selectbox("対象列", df.columns, key="cast_col")
    current_dtype = str(df[col].dtype) if col else ""
    st.caption(f"現在の型: {current_dtype}")

    dtype = st.selectbox(
        "変換先の型",
        ["str", "int64", "float64", "datetime", "category"],
        key="cast_dtype"
    )

    if st.button("適用", type="primary", key="cast_apply"):
        apply_and_record("cast_type", col, {"dtype": dtype})
        st.success(f"型変換完了")
        st.rerun()


def render_trim_panel(df: pd.DataFrame):
    """空白除去パネル"""
    object_cols = df.select_dtypes(include=['object']).columns.tolist()

    if not object_cols:
        st.info("文字列列がありません")
        return

    col = st.selectbox("対象列", object_cols, key="trim_col")
    side = st.selectbox("除去位置", ["both", "left", "right"], key="trim_side")

    if st.button("適用", type="primary", key="trim_apply"):
        apply_and_record("trim", col, {"side": side})
        st.success(f"空白除去完了")
        st.rerun()


def render_data_grid(df: pd.DataFrame):
    """データグリッド表示"""
    try:
        from st_aggrid import AgGrid, GridOptionsBuilder

        gb = GridOptionsBuilder.from_dataframe(df.head(100))
        gb.configure_pagination(paginationAutoPageSize=True)
        gb.configure_default_column(filterable=True, sorteable=True)
        grid_options = gb.build()

        AgGrid(
            df.head(100),
            gridOptions=grid_options,
            height=400,
            fit_columns_on_grid_load=True
        )

    except ImportError:
        # AgGridがない場合はst.dataframeを使用
        st.dataframe(df.head(100), use_container_width=True, height=400)


def render_recipe_history():
    """レシピ履歴表示"""
    steps = st.session_state.recipe_manager.steps

    if not steps:
        st.info("まだ変換操作がありません")
        return

    for step in steps:
        step_id = step.get("id", "?")
        desc = format_step_description(step)

        col1, col2 = st.columns([9, 1])
        with col1:
            st.text(f"{step_id}. {desc}")
        with col2:
            if st.button("×", key=f"del_step_{step_id}"):
                st.session_state.recipe_manager.remove_step(step_id)
                st.rerun()
