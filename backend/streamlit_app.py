"""
ML Demo Platform - 入口ページ
"""
import streamlit as st

from lib import get_supabase_client, init_session_state

# ページ設定
st.set_page_config(
    page_title="ML Demo Platform",
    page_icon="🏠",
    layout="wide"
)

# セッション状態の初期化
init_session_state()

st.title("🏠 ML Demo Platform")
st.caption("機械学習デモ・データクレンジング・料率最適化プラットフォーム")

st.divider()

# アプリ一覧
col1, col2, col3 = st.columns(3)

with col1:
    st.markdown("### 🤖 Model Learning")
    st.markdown("""
    機械学習モデルの学習・評価
    - 線形回帰
    - ロジスティック回帰
    - LightGBM
    """)
    st.page_link("pages/0_model_learning.py", label="Model Learning を開く", icon="🤖")

with col2:
    st.markdown("### 🧹 Data Cleansing")
    st.markdown("""
    データ品質管理・クレンジング
    - 品質チェック
    - 変換レシピ
    - ドリフト検出
    """)
    st.page_link("pages/1_cleansing.py", label="Data Cleansing を開く", icon="🧹")

with col3:
    st.markdown("### 📊 Ratebook Optimization")
    st.markdown("""
    Larrard論文に基づく料率最適化
    - 需要モデル分析
    - レートブック編集
    - 最適化実行
    """)
    st.page_link("pages/2_ratebook.py", label="Ratebook Optimization を開く", icon="📊")

st.divider()

# フッター
col1, col2 = st.columns([3, 1])

with col1:
    st.markdown("**📚 開発者ドキュメント**")
    st.caption("MkDocsで構築された技術ドキュメント: `make docs` で起動 → http://localhost:8080")

with col2:
    # Supabase接続状態
    supabase = get_supabase_client()
    if supabase:
        st.success("🔗 Supabase接続中")
    else:
        st.info("💡 Supabase未接続")
