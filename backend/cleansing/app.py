"""
データクレンジングアプリ - メインアプリケーション
"""
import streamlit as st
import pandas as pd
import sys
from pathlib import Path

# パス追加
sys.path.insert(0, str(Path(__file__).parent.parent))

from lib import get_supabase_client
from cleansing.lib import generate_sample_data, RecipeManager, TransformEngine, CleansingDB
from cleansing.lib.data.file_reader import (
    read_file,
    render_file_settings_panel,
    init_file_settings,
    SUPPORTED_EXTENSIONS,
)
from cleansing.views import (
    render_overview_tab,
    render_workspace_tab,
    render_drift_tab,
    render_reports_tab,
    render_export_tab,
)
from cleansing.tests.conftest import (
    generate_case1_label_chaos,
    generate_case2_silent_drift,
    generate_case3_cardinality_explosion,
    generate_case4_type_null_corruption,
    generate_case5_logic_error,
    generate_case6_whitespace_issues,
    generate_case7_pii_leakage,
    generate_case8_date_format_inconsistency,
)


# ============================================
# テストケース定義
# ============================================
TEST_CASES = {
    "Case 1: Label Chaos（ラベル混乱）": {
        "generator": generate_case1_label_chaos,
        "has_reference": True,
        "description": """
**問題:**
- 未知のラベル追加 ("Unknown", "Other")
- 表記ゆれ ("Elec" vs "Electronics")
- 大文字小文字の揺れ ("tokyo" vs "Tokyo")

**検証ポイント:** Drift Detection → ラベル検出
        """,
        "recommended_tab": "Drift Detection",
    },
    "Case 2: Silent Drift（分布変化）": {
        "generator": generate_case2_silent_drift,
        "has_reference": True,
        "description": """
**問題:**
- ラベル自体は同じだが、分布が大幅に変化
- Premium: 15% → 50%
- PSI > 0.25 となる変化

**検証ポイント:** Drift Detection → PSI スコア
        """,
        "recommended_tab": "Drift Detection",
    },
    "Case 3: Cardinality Explosion（カーディナリティ爆発）": {
        "generator": generate_case3_cardinality_explosion,
        "has_reference": True,
        "description": """
**問題:**
- カテゴリ列がフリーテキスト化
- location: 5種類 → 200種類
- product_code: 20種類 → 500種類

**検証ポイント:** Overview → カテゴリ変数の分布
        """,
        "recommended_tab": "Overview",
    },
    "Case 4: Type/Null Corruption（型・欠損値異常）": {
        "generator": generate_case4_type_null_corruption,
        "has_reference": True,
        "description": """
**問題:**
- 数値列に文字列混入 ("N/A", "TBD", "-")
- NULL率の急増 (0% → 30%)
- 型の変化

**検証ポイント:** Overview → データ品質
        """,
        "recommended_tab": "Overview",
    },
    "Case 5: Logic Error（ビジネスルール違反）": {
        "generator": generate_case5_logic_error,
        "has_reference": False,
        "description": """
**問題:**
- 無効な年齢値 (age < 0, age > 150)
- 開始日 > 終了日
- ビジネスルール違反

**検証ポイント:** Workspace → カスタム検証
        """,
        "recommended_tab": "Workspace",
    },
    "Case 6: Whitespace Issues（空白問題）": {
        "generator": generate_case6_whitespace_issues,
        "has_reference": False,
        "description": """
**問題:**
- 先頭・末尾の空白
- 全角スペース
- タブ・改行・不可視文字

**検証ポイント:** Workspace → 空白除去 (Trim)
        """,
        "recommended_tab": "Workspace",
    },
    "Case 7: PII Leakage（個人情報混入）": {
        "generator": generate_case7_pii_leakage,
        "has_reference": False,
        "description": """
**問題:**
- 電話番号 (090-XXXX-XXXX)
- メールアドレス
- クレジットカード番号風
- 詳細住所

**検証ポイント:** Overview → 詳細プロファイリング
        """,
        "recommended_tab": "Overview",
    },
    "Case 8: Date Format Inconsistency（日付フォーマット混在）": {
        "generator": generate_case8_date_format_inconsistency,
        "has_reference": False,
        "description": """
**問題:**
- 複数の日付フォーマットが混在
- ISO, US, EU, 日本語形式
- パースできない無効な日付

**検証ポイント:** Overview → 列別統計
        """,
        "recommended_tab": "Overview",
    },
}


# ページ設定（スタンドアロン実行時のみ）
# マルチページアプリとして実行される場合は親がset_page_configを呼ぶ
def _safe_set_page_config():
    """ページ設定を安全に行う（既に設定済みの場合はスキップ）"""
    try:
        st.set_page_config(
            page_title="データクレンジング",
            page_icon="🧹",
            layout="wide"
        )
    except st.errors.StreamlitAPIException:
        # 既にset_page_configが呼ばれている場合は無視
        pass

_safe_set_page_config()


def init_session_state():
    """セッション状態の初期化"""
    if "cleansing_df" not in st.session_state:
        st.session_state.cleansing_df = None
    if "cleansing_df_original" not in st.session_state:
        st.session_state.cleansing_df_original = None
    if "cleansing_df_reference" not in st.session_state:
        st.session_state.cleansing_df_reference = None
    if "recipe_manager" not in st.session_state:
        st.session_state.recipe_manager = RecipeManager()
    if "transform_engine" not in st.session_state:
        st.session_state.transform_engine = TransformEngine()
    if "df_history" not in st.session_state:
        st.session_state.df_history = []
    if "cleansing_project_id" not in st.session_state:
        st.session_state.cleansing_project_id = None

    # ファイル読み込み設定を初期化
    init_file_settings()


def render_sidebar():
    """サイドバーの描画"""
    with st.sidebar:
        st.title("🧹 Data Cleansing")

        st.divider()

        # プロジェクト選択
        st.subheader("プロジェクト")

        supabase = get_supabase_client()
        if supabase:
            db = CleansingDB(supabase)
            projects = db.get_projects()
            project_names = ["新規作成..."] + [p["name"] for p in projects]

            selected_idx = st.selectbox(
                "プロジェクト選択",
                range(len(project_names)),
                format_func=lambda i: project_names[i],
                key="project_select",
                label_visibility="collapsed"
            )

            if selected_idx == 0:
                # 新規作成
                new_name = st.text_input("プロジェクト名", key="new_project_name")
                if st.button("作成", key="create_project") and new_name:
                    result = db.create_project(new_name)
                    if result:
                        st.session_state.cleansing_project_id = result["id"]
                        st.success(f"プロジェクト '{new_name}' を作成しました")
                        st.rerun()
            else:
                st.session_state.cleansing_project_id = projects[selected_idx - 1]["id"]

        st.divider()

        # ファイル読み込み設定
        render_file_settings_panel()

        st.divider()

        # データ読み込み
        st.subheader("データ読込")

        uploaded = st.file_uploader(
            "ファイルをアップロード",
            type=SUPPORTED_EXTENSIONS,
            key="data_upload",
            help="対応形式: CSV, Excel (.xlsx, .xls), TSV, TXT, JSON"
        )

        if uploaded:
            try:
                df = read_file(uploaded, uploaded.name)
                st.session_state.cleansing_df = df
                st.session_state.cleansing_df_original = df.copy()
                # レシピをリセット
                st.session_state.recipe_manager = RecipeManager()
                st.session_state.df_history = []
                st.success(f"✓ {len(df):,}行を読み込みました")
                st.caption(f"📄 {uploaded.name}")
            except Exception as e:
                st.error(f"読み込みエラー: {e}")
                st.info("💡 ファイル読込設定でエンコーディングや区切り文字を変更してみてください")

        # サンプルデータ生成
        if st.button("📊 サンプルデータを生成", key="gen_sample"):
            df_2024, df_2025 = generate_sample_data()
            st.session_state.cleansing_df = df_2025
            st.session_state.cleansing_df_original = df_2025.copy()
            st.session_state.cleansing_df_reference = df_2024
            st.session_state.recipe_manager = RecipeManager()
            st.session_state.df_history = []
            st.success("サンプルデータを生成しました")
            st.caption("2024年: 基準データ")
            st.caption("2025年: 汚いデータ（問題あり）")

        st.divider()

        # テストケース選択
        st.subheader("🧪 テストケース")

        selected_case = st.selectbox(
            "テストケースを選択",
            ["選択してください..."] + list(TEST_CASES.keys()),
            key="test_case_select",
            label_visibility="collapsed"
        )

        if selected_case != "選択してください...":
            case_config = TEST_CASES[selected_case]

            with st.expander("ℹ️ ケースの説明", expanded=False):
                st.markdown(case_config["description"])
                st.info(f"推奨タブ: **{case_config['recommended_tab']}**")

            if st.button("🔬 テストデータを読込", key="load_test_case", type="primary"):
                result = case_config["generator"]()

                if case_config["has_reference"]:
                    df_ref, df_cur = result
                    st.session_state.cleansing_df = df_cur
                    st.session_state.cleansing_df_original = df_cur.copy()
                    st.session_state.cleansing_df_reference = df_ref
                    st.success(f"✓ 読込完了")
                    st.caption(f"現在: {len(df_cur):,}行 / 基準: {len(df_ref):,}行")
                else:
                    df = result
                    st.session_state.cleansing_df = df
                    st.session_state.cleansing_df_original = df.copy()
                    st.session_state.cleansing_df_reference = None
                    st.success(f"✓ 読込完了 ({len(df):,}行)")

                st.session_state.recipe_manager = RecipeManager()
                st.session_state.df_history = []
                st.rerun()

        st.divider()

        # 現在のデータ状態
        st.subheader("現在のデータ")
        if st.session_state.cleansing_df is not None:
            df = st.session_state.cleansing_df
            st.caption(f"行数: {len(df):,}")
            st.caption(f"列数: {len(df.columns)}")

            recipe = st.session_state.recipe_manager
            if recipe and recipe.steps:
                st.caption(f"変換ステップ: {len(recipe.steps)}")
        else:
            st.caption("データなし")

        st.divider()

        # 保存済みレシピ
        if supabase and st.session_state.cleansing_project_id:
            st.subheader("保存済みレシピ")
            db = CleansingDB(supabase)
            recipes = db.get_recipes(st.session_state.cleansing_project_id)

            if recipes:
                for r in recipes[:5]:
                    if st.button(
                        f"📜 {r['name']} (v{r['version']})",
                        key=f"load_recipe_{r['id']}"
                    ):
                        # レシピを読み込む
                        st.session_state.recipe_manager.from_list(r["steps"])
                        st.success(f"レシピ '{r['name']}' を読み込みました")
            else:
                st.caption("保存済みレシピなし")

        st.divider()

        # メインアプリへのリンク
        st.markdown("**🔗 その他のツール**")
        st.page_link("pages/0_model_learning.py", label="Model Learning", icon="🤖")
        st.page_link("pages/2_ratebook.py", label="Ratebook Optimization", icon="📊")

        st.divider()

        # 接続状態
        if supabase:
            st.success("🔗 Supabase接続中")
        else:
            st.warning("⚠️ Supabase未接続")


def main():
    """メイン関数"""
    init_session_state()

    st.title("🧹 データクレンジングアプリ")
    st.caption("AWS Glue DataBrew風のデータクレンジングツール")

    # サイドバー
    render_sidebar()

    # メインコンテンツ
    if st.session_state.cleansing_df is None:
        st.info("👈 サイドバーからデータを読み込んでください")

        # クイックスタート
        st.subheader("クイックスタート")
        st.markdown("""
        1. **CSVファイルをアップロード** または **サンプルデータを生成**
        2. **Overview** タブでデータの概要を確認
        3. **Workspace** タブで変換操作を実行
        4. **Drift** タブで基準データとの差異を検出
        5. **Export** タブでクレンジング済みデータとレシピを保存
        """)

        return

    # タブ
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📊 Overview",
        "🔧 Workspace",
        "🔍 Drift",
        "📈 Reports",
        "📥 Export"
    ])

    with tab1:
        render_overview_tab()

    with tab2:
        render_workspace_tab()

    with tab3:
        render_drift_tab()

    with tab4:
        render_reports_tab()

    with tab5:
        render_export_tab()


if __name__ == "__main__":
    main()
