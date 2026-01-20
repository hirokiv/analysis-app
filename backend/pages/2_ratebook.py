"""
Ratebook Optimization - Streamlit Page

Larrard論文に基づくレートブック最適化プラットフォーム
"""

import streamlit as st
import pandas as pd
import sys
from pathlib import Path

# パス追加
sys.path.insert(0, str(Path(__file__).parent.parent))

from lib import get_supabase_client, init_session_state
from ratebook.views import (
    render_data_overview_tab,
    render_statistics_tab,
    render_price_elasticity_tab,
    render_ratebook_editor_tab,
    render_optimizer_tab,
    render_results_tab,
)
from ratebook.lib import (
    generate_insurance_sample_data,
    generate_simple_sample_data,
    get_sample_ratebook,
    Ratebook,
)


# ページ設定
def _safe_set_page_config():
    """ページ設定を安全に行う"""
    try:
        st.set_page_config(
            page_title="Ratebook Optimization",
            page_icon="📊",
            layout="wide"
        )
    except st.errors.StreamlitAPIException:
        pass


_safe_set_page_config()


def render_sidebar():
    """サイドバーの描画"""
    with st.sidebar:
        st.title("📊 Ratebook Optimization")
        st.caption("Larrard論文に基づく料率最適化")

        st.divider()

        # サンプルデータ＆レートブック一括読込
        st.subheader("📊 Quick Start")

        if st.button("🚀 サンプルデータ＆レートブックを読込", key="gen_sample_all", type="primary"):
            # サンプルデータを生成（1000件）
            df = generate_simple_sample_data(n_samples=1000)
            st.session_state.df = df
            st.session_state.df_original = df.copy()
            st.session_state.target_name = "conversion"

            # サンプルレートブックを読込
            rb_dict = get_sample_ratebook()
            st.session_state.ratebook = Ratebook.from_dict(rb_dict)
            st.session_state.ratebook_id = None

            st.success("✅ サンプルデータ（1,000件）とレートブックを読み込みました")
            st.caption("次に **Price Elasticity** タブでモデルを確認してください")

        with st.expander("ℹ️ データ構造"):
            st.markdown("""
            **特徴量（モデル学習に使用）:**
            - `price_ratio`: 価格比率（1.0=基準）
            - `age_group_*`, `region_*` 等: カテゴリダミー

            **目的変数:**
            - `conversion`: 成約フラグ (0/1)

            **参照用（_で始まる列、学習に使わない）:**
            - `_price`, `_cost`: 金額計算用
            - `_age_group`, `_region` 等: 最適化計算用
            """)

        st.divider()

        # 現在のモデル状態
        st.subheader("Model Status")

        if "model" in st.session_state and st.session_state.model is not None:
            model_type = st.session_state.get("model_type", "unknown")
            task_type = st.session_state.get("task_type", "unknown")

            if task_type == "classification":
                st.success("✅ 分類モデル利用可能")
            else:
                st.warning("⚠️ 回帰モデル（弾力性分析不可）")

            st.caption(f"Type: {model_type}")
            st.caption(f"Task: {task_type}")

            features = st.session_state.get("features_used", [])
            if features:
                st.caption(f"Features: {len(features)}")
        else:
            st.warning("⚠️ モデルなし")
            st.caption("Price Elasticityタブを表示してください")

        st.divider()

        # 現在のレートブック
        st.subheader("Ratebook Status")
        if "ratebook" in st.session_state and st.session_state.ratebook is not None:
            rb = st.session_state.ratebook
            st.success(f"✅ {rb.name}")
            st.caption(f"Base: ¥{rb.base_price:,.0f}")
            st.caption(f"Factors: {len(rb.factors)}")
        else:
            st.warning("⚠️ レートブックなし")

        st.divider()

        # 他のアプリへのリンク
        st.markdown("**🔗 その他のツール**")
        st.page_link("pages/1_cleansing.py", label="Data Cleansing", icon="🧹")
        st.page_link("pages/0_model_learning.py", label="Model Learning", icon="🤖")

        st.divider()

        # Supabase接続状態
        supabase = get_supabase_client()
        if supabase:
            st.success("🔗 Supabase接続中")
        else:
            st.warning("⚠️ Supabase未接続")


def main():
    """メイン関数"""
    # セッション状態の初期化
    init_session_state()

    st.title("📊 Ratebook Optimization")
    st.caption("Larrard論文に基づく商業価格最適化プラットフォーム")

    # サイドバー
    render_sidebar()

    # タブ
    tab0, tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📋 Data Overview",
        "📊 Statistics",
        "💰 Price Elasticity",
        "📝 Ratebook Editor",
        "⚡ Optimizer",
        "📋 Results",
    ])

    with tab0:
        render_data_overview_tab()

    with tab1:
        render_statistics_tab()

    with tab2:
        render_price_elasticity_tab()

    with tab3:
        render_ratebook_editor_tab()

    with tab4:
        render_optimizer_tab()

    with tab5:
        render_results_tab()


if __name__ == "__main__":
    main()
