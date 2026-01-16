"""
ドキュメントページ: MkDocsの埋め込み
"""
import streamlit as st


def render_docs_page():
    """ドキュメントページをレンダリング"""
    # MkDocsサーバーのURL（ポート8502で起動）
    MKDOCS_URL = "http://localhost:8502"

    st.markdown(
        f"""
        <style>
            .mkdocs-iframe {{
                width: 100%;
                height: 85vh;
                border: 1px solid #ddd;
                border-radius: 8px;
            }}
        </style>
        <iframe src="{MKDOCS_URL}" class="mkdocs-iframe"></iframe>
        """,
        unsafe_allow_html=True
    )

    st.caption("💡 MkDocsサーバーが起動していない場合: `cd .. && .venv/bin/mkdocs serve -a localhost:8502`")
