"""
Model Learning - メインアプリケーション

機械学習モデルの学習・評価（線形回帰・ロジスティック回帰・LightGBM）
"""
import streamlit as st
import sys
from pathlib import Path

# パス追加
sys.path.insert(0, str(Path(__file__).parent.parent))

from lib import get_supabase_client, init_session_state
from model_learning.views import (
    render_data_page,
    render_viz_page,
    render_training_page,
    render_prediction_page,
)
from views.docs_page import render_docs_page


def _safe_set_page_config():
    """ページ設定を安全に行う"""
    try:
        st.set_page_config(
            page_title="Model Learning",
            page_icon="🤖",
            layout="wide"
        )
    except st.errors.StreamlitAPIException:
        pass


def render_sidebar():
    """サイドバーの描画"""
    with st.sidebar:
        st.title("🤖 Model Learning")
        st.caption("機械学習モデルの学習・評価")

        st.divider()

        # 現在のモデル状態
        st.subheader("Model Status")

        if "model" in st.session_state and st.session_state.model is not None:
            model_type = st.session_state.get("model_type", "unknown")
            task_type = st.session_state.get("task_type", "unknown")

            if task_type == "classification":
                st.success("✅ 分類モデル利用可能")
            else:
                st.success("✅ 回帰モデル利用可能")

            st.caption(f"Type: {model_type}")
            st.caption(f"Task: {task_type}")

            features = st.session_state.get("features_used", [])
            if features:
                st.caption(f"Features: {len(features)}")
        else:
            st.warning("⚠️ モデルなし")
            st.caption("モデル学習タブで学習してください")

        st.divider()

        # 他のアプリへのリンク
        st.markdown("**🔗 その他のツール**")
        st.page_link("pages/1_cleansing.py", label="Data Cleansing", icon="🧹")
        st.page_link("pages/2_ratebook.py", label="Ratebook Optimization", icon="📊")

        st.divider()

        # Supabase接続状態
        supabase = get_supabase_client()
        if supabase:
            st.success("🔗 Supabase接続中")
        else:
            st.warning("⚠️ Supabase未接続")


def main():
    """メイン関数"""
    _safe_set_page_config()

    # セッション状態の初期化
    init_session_state()

    st.title("🤖 Model Learning")
    st.caption("機械学習モデルの学習・評価（線形回帰・ロジスティック回帰・LightGBM）")

    # 開発者モード判定（URLに ?devdocs をつけるとドキュメントページ）
    is_devdocs_mode = "devdocs" in st.query_params

    if is_devdocs_mode:
        # 開発者ドキュメントモード
        with st.sidebar:
            st.title("🤖 Model Learning")
            st.caption("🔧 開発者モード")
            if st.button("← アプリに戻る"):
                st.query_params.clear()
                st.rerun()
        render_docs_page()
        return

    # サイドバー
    render_sidebar()

    # タブ
    tab1, tab2, tab3, tab4 = st.tabs([
        "📁 データ",
        "📈 可視化",
        "🤖 モデル学習",
        "🔮 予測",
    ])

    with tab1:
        render_data_page()

    with tab2:
        render_viz_page()

    with tab3:
        render_training_page()

    with tab4:
        render_prediction_page()


if __name__ == "__main__":
    main()
