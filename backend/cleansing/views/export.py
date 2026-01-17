"""
Export タブ - データ・レシピのエクスポート
"""

import streamlit as st
import pandas as pd
import json
from datetime import datetime


def render_export_tab():
    """Export タブの描画"""
    st.header("Export")

    if "cleansing_df" not in st.session_state or st.session_state.cleansing_df is None:
        st.info("データを読み込んでください")
        return

    df = st.session_state.cleansing_df
    df_original = st.session_state.get("cleansing_df_original")
    recipe_manager = st.session_state.get("recipe_manager")

    # サマリー
    st.subheader("処理サマリー")

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        original_rows = len(df_original) if df_original is not None else "-"
        st.metric("入力行数", f"{original_rows:,}" if isinstance(original_rows, int) else original_rows)
    with col2:
        st.metric("出力行数", f"{len(df):,}")
    with col3:
        steps_count = len(recipe_manager.steps) if recipe_manager else 0
        st.metric("変換ステップ", steps_count)
    with col4:
        cols_diff = ""
        if df_original is not None:
            diff = len(df_original.columns) - len(df.columns)
            if diff > 0:
                cols_diff = f" (-{diff})"
            elif diff < 0:
                cols_diff = f" (+{abs(diff)})"
        st.metric("列数", f"{len(df.columns)}{cols_diff}")

    st.divider()

    # データエクスポート
    st.subheader("データエクスポート")

    filename = st.text_input("ファイル名", value="cleaned_data", key="export_filename")

    col1, col2 = st.columns(2)

    with col1:
        csv_data = df.to_csv(index=False).encode('utf-8')
        st.download_button(
            label="📥 CSVダウンロード",
            data=csv_data,
            file_name=f"{filename}.csv",
            mime="text/csv",
            type="primary"
        )

    with col2:
        # Excel形式（オプション）
        try:
            import io
            buffer = io.BytesIO()
            df.to_excel(buffer, index=False, engine='openpyxl')
            buffer.seek(0)

            st.download_button(
                label="📥 Excelダウンロード",
                data=buffer,
                file_name=f"{filename}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
        except ImportError:
            st.caption("Excel出力にはopenpyxlが必要です")

    st.divider()

    # レシピ保存
    st.subheader("レシピ保存")

    if not recipe_manager or not recipe_manager.steps:
        st.info("変換操作がありません")
    else:
        recipe_name = st.text_input(
            "レシピ名",
            value=f"recipe_{datetime.now().strftime('%Y%m%d')}",
            key="export_recipe_name"
        )
        recipe_desc = st.text_area("説明", height=80, key="export_recipe_desc")

        col1, col2 = st.columns(2)

        with col1:
            # Supabase保存
            if st.button("💾 Supabaseに保存", type="primary"):
                try:
                    # Supabaseクライアント取得
                    from ..lib import CleansingDB
                    import sys
                    sys.path.append('/Users/hiroki16/project/logistic-regression-demo/backend')
                    from lib import get_supabase_client

                    client = get_supabase_client()
                    if client:
                        db = CleansingDB(client)
                        project_id = st.session_state.get("cleansing_project_id")

                        if project_id:
                            result = db.save_recipe(
                                project_id=project_id,
                                name=recipe_name,
                                steps=recipe_manager.steps,
                                description=recipe_desc
                            )
                            if result:
                                st.success(f"レシピを保存しました (v{result.get('version', 1)})")
                            else:
                                st.error("保存に失敗しました")
                        else:
                            st.warning("プロジェクトが選択されていません")
                    else:
                        st.error("Supabase未接続")
                except Exception as e:
                    st.error(f"保存エラー: {e}")

        with col2:
            # JSONダウンロード
            recipe_json = json.dumps({
                "name": recipe_name,
                "description": recipe_desc,
                "version": "1.0",
                "created_at": datetime.now().isoformat(),
                "steps": recipe_manager.steps
            }, indent=2, ensure_ascii=False)

            st.download_button(
                label="📥 JSONダウンロード",
                data=recipe_json.encode('utf-8'),
                file_name=f"{recipe_name}.json",
                mime="application/json"
            )

        # レシピプレビュー
        with st.expander("レシピ内容プレビュー"):
            st.json(recipe_manager.steps)

    st.divider()

    # レシピ読み込み
    st.subheader("レシピ読み込み")

    uploaded_recipe = st.file_uploader("レシピJSONをアップロード", type=["json"], key="import_recipe")

    if uploaded_recipe:
        try:
            recipe_data = json.load(uploaded_recipe)
            steps = recipe_data.get("steps", [])

            st.success(f"レシピを読み込みました: {len(steps)}ステップ")

            with st.expander("レシピ内容"):
                st.json(steps)

            if st.button("このレシピを適用", type="primary"):
                from ..lib import TransformEngine, RecipeManager

                engine = TransformEngine()
                df_result, summary = engine.apply_recipe(df, steps)

                st.session_state.cleansing_df = df_result

                # レシピマネージャーを更新
                new_manager = RecipeManager()
                new_manager.from_list(steps)
                st.session_state.recipe_manager = new_manager

                st.success(f"レシピを適用しました: {summary['rows_affected']}行を変換")
                st.rerun()

        except json.JSONDecodeError:
            st.error("無効なJSONファイルです")
        except Exception as e:
            st.error(f"読み込みエラー: {e}")
