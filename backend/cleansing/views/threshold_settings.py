"""
Threshold Settings - しきい値設定
"""

import streamlit as st


# ============================================
# しきい値のデフォルト値と説明
# ============================================
THRESHOLD_CONFIGS = {
    "psi_warning": {
        "label": "PSI Warning しきい値",
        "default": 0.10,
        "min": 0.01,
        "max": 0.50,
        "step": 0.01,
        "help": """
**PSI (Population Stability Index)** は分布の安定性を測る指標です。

| PSI値 | 解釈 | 推奨アクション |
|-------|------|----------------|
| < 0.10 | 変化なし | 監視継続 |
| 0.10 - 0.25 | 軽微な変化 | 原因調査 |
| > 0.25 | 大幅な変化 | 即時対応 |

**決め方のヒント:**
- 厳格な監視が必要 → **0.05〜0.10**
- 標準的な監視 → **0.10**（推奨）
- 緩やかな監視 → **0.15〜0.20**
        """,
    },
    "psi_critical": {
        "label": "PSI Critical しきい値",
        "default": 0.25,
        "min": 0.10,
        "max": 1.00,
        "step": 0.05,
        "help": """
**Critical** は即時対応が必要なレベルです。

**業界標準:** 0.25が広く使われています（金融業界由来）

**決め方のヒント:**
- 金融・医療など規制業界 → **0.20〜0.25**
- 一般的なWebサービス → **0.25**（推奨）
- 探索的な分析 → **0.30〜0.50**

⚠️ Warning より大きい値を設定してください
        """,
    },
    "similarity_threshold": {
        "label": "類似度しきい値（表記ゆれ検出）",
        "default": 0.70,
        "min": 0.50,
        "max": 0.95,
        "step": 0.05,
        "help": """
**類似度** は文字列の一致度（0〜1）です。表記ゆれの自動検出に使用します。

| 類似度 | 検出例 |
|--------|--------|
| 0.90+ | `Tokyo` ↔ `tokyo`（大文字小文字のみ） |
| 0.70-0.90 | `Tokyo` ↔ `Tokyo-to`（接尾辞追加） |
| 0.50-0.70 | `Electronics` ↔ `Elec`（略語） |

**決め方のヒント:**
- 誤検出を減らしたい → **0.80〜0.90**
- バランス重視 → **0.70**（推奨）
- 漏れを減らしたい → **0.50〜0.60**
        """,
    },
    "cardinality_threshold": {
        "label": "カーディナリティしきい値",
        "default": 50,
        "min": 10,
        "max": 500,
        "step": 10,
        "help": """
**カーディナリティ** はユニーク値の数です。これを超えると「高カーディナリティ」と判定します。

**問題になるケース:**
- カテゴリ列がフリーテキスト化した
- IDが誤って混入した
- 入力ミスで値が増殖した

**決め方のヒント:**
- 都道府県（47種） → **50〜100**
- 商品カテゴリ → **20〜50**
- ユーザー属性 → **10〜30**

💡 基準データのカーディナリティ × 2〜3 が目安
        """,
    },
    "null_spike_threshold": {
        "label": "NULL急増しきい値",
        "default": 0.10,
        "min": 0.01,
        "max": 0.50,
        "step": 0.01,
        "help": """
**NULL急増** は欠損値の増加率です。基準データと比較して、この値以上増加した場合にアラートします。

| 増加率 | 例（基準5% → 現在） |
|--------|---------------------|
| 0.05 | 5% → 10%以上でアラート |
| 0.10 | 5% → 15%以上でアラート |
| 0.20 | 5% → 25%以上でアラート |

**決め方のヒント:**
- データ品質を厳格に管理 → **0.05**
- 標準的な管理 → **0.10**（推奨）
- 欠損が多いデータ → **0.15〜0.20**
        """,
    },
}


def init_threshold_state():
    """しきい値のセッション状態を初期化"""
    if "drift_thresholds" not in st.session_state:
        st.session_state.drift_thresholds = {
            key: config["default"]
            for key, config in THRESHOLD_CONFIGS.items()
        }


def render_threshold_settings():
    """しきい値設定パネル"""
    with st.expander("⚙️ 検出しきい値の設定", expanded=False):
        st.markdown("""
        各しきい値を調整して、検出の感度を変更できます。
        **ℹ️ マークにカーソルを合わせると詳細な説明が表示されます。**
        """)

        col1, col2 = st.columns(2)

        with col1:
            # PSI Warning
            config = THRESHOLD_CONFIGS["psi_warning"]
            st.session_state.drift_thresholds["psi_warning"] = st.slider(
                config["label"],
                min_value=config["min"],
                max_value=config["max"],
                value=st.session_state.drift_thresholds["psi_warning"],
                step=config["step"],
                help=config["help"],
                key="slider_psi_warning"
            )

            # 類似度
            config = THRESHOLD_CONFIGS["similarity_threshold"]
            st.session_state.drift_thresholds["similarity_threshold"] = st.slider(
                config["label"],
                min_value=config["min"],
                max_value=config["max"],
                value=st.session_state.drift_thresholds["similarity_threshold"],
                step=config["step"],
                help=config["help"],
                key="slider_similarity"
            )

            # NULL急増
            config = THRESHOLD_CONFIGS["null_spike_threshold"]
            st.session_state.drift_thresholds["null_spike_threshold"] = st.slider(
                config["label"],
                min_value=config["min"],
                max_value=config["max"],
                value=st.session_state.drift_thresholds["null_spike_threshold"],
                step=config["step"],
                help=config["help"],
                key="slider_null_spike"
            )

        with col2:
            # PSI Critical
            config = THRESHOLD_CONFIGS["psi_critical"]
            st.session_state.drift_thresholds["psi_critical"] = st.slider(
                config["label"],
                min_value=config["min"],
                max_value=config["max"],
                value=st.session_state.drift_thresholds["psi_critical"],
                step=config["step"],
                help=config["help"],
                key="slider_psi_critical"
            )

            # カーディナリティ
            config = THRESHOLD_CONFIGS["cardinality_threshold"]
            st.session_state.drift_thresholds["cardinality_threshold"] = st.slider(
                config["label"],
                min_value=config["min"],
                max_value=config["max"],
                value=st.session_state.drift_thresholds["cardinality_threshold"],
                step=config["step"],
                help=config["help"],
                key="slider_cardinality"
            )

        # リセットボタン
        if st.button("デフォルトに戻す", key="reset_thresholds"):
            st.session_state.drift_thresholds = {
                key: config["default"]
                for key, config in THRESHOLD_CONFIGS.items()
            }
            st.rerun()

        # 現在の設定表示
        st.markdown("---")
        st.markdown("**現在の設定:**")
        settings_text = " | ".join([
            f"PSI⚠️={st.session_state.drift_thresholds['psi_warning']:.2f}",
            f"PSI🔴={st.session_state.drift_thresholds['psi_critical']:.2f}",
            f"類似度={st.session_state.drift_thresholds['similarity_threshold']:.2f}",
            f"カーディナリティ={st.session_state.drift_thresholds['cardinality_threshold']}",
            f"NULL急増={st.session_state.drift_thresholds['null_spike_threshold']:.2f}",
        ])
        st.code(settings_text)
