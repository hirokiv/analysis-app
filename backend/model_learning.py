"""
ML Demo - メインアプリケーション
"""
import streamlit as st

from lib import (
    get_supabase_client,
    init_session_state,
)
from views import (
    render_data_page,
    render_viz_page,
    render_training_page,
    render_prediction_page,
    render_docs_page,
)


# ページ設定
st.set_page_config(
    page_title="Model Learning",
    page_icon="🤖",
    layout="wide"
)

st.title("🤖 Model Learning")
st.caption("機械学習モデルの学習・評価（線形回帰・ロジスティック回帰・LightGBM）")

# セッション状態の初期化（Supabaseから読み込み）
init_session_state()

# 開発者モード判定（URLに ?devdocs をつけるとドキュメントページ）
is_devdocs_mode = "devdocs" in st.query_params

# サイドバー
with st.sidebar:
    st.title("🤖 Model Learning")

    if is_devdocs_mode:
        # 開発者ドキュメントモード
        st.caption("🔧 開発者モード")
        selected_page = "📚 ドキュメント"
        if st.button("← アプリに戻る"):
            st.query_params.clear()
            st.rerun()
    else:
        # 通常モード
        selected_page = st.radio(
            "ページ",
            ["📁 データ", "📈 可視化", "🤖 モデル学習", "🔮 予測"],
            label_visibility="collapsed"
        )

    st.markdown("---")

    # 他のアプリへのリンク
    st.markdown("**🔗 その他のツール**")
    st.page_link("pages/1_cleansing.py", label="Data Cleansing", icon="🧹")
    st.page_link("pages/2_ratebook.py", label="Ratebook Optimization", icon="📊")

    st.markdown("---")

    # Supabase接続状態
    supabase = get_supabase_client()
    if supabase:
        st.success("🔗 Supabase接続中")
    else:
        st.warning("⚠️ Supabase未接続")

# ページルーティング
if selected_page == "📁 データ":
    render_data_page()
elif selected_page == "📈 可視化":
    render_viz_page()
elif selected_page == "🤖 モデル学習":
    render_training_page()
elif selected_page == "🔮 予測":
    render_prediction_page()
elif selected_page == "📚 ドキュメント":
    render_docs_page()
