"""
Streamlit ページモジュール
"""
from .data_page import render_data_page
from .viz_page import render_viz_page
from .training_page import render_training_page
from .prediction_page import render_prediction_page
from .docs_page import render_docs_page

__all__ = [
    "render_data_page",
    "render_viz_page",
    "render_training_page",
    "render_prediction_page",
    "render_docs_page",
]
