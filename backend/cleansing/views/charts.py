"""
Charts - グラフ描画関数
"""

import streamlit as st
import pandas as pd


def render_distribution_comparison(ref_dist: dict, cur_dist: dict, max_labels: int = 15):
    """分布比較チャートを描画"""
    import altair as alt

    # 全ラベルを取得
    all_labels = set(ref_dist.keys()) | set(cur_dist.keys())

    # 各ラベルの最大頻度（ref/curのうち大きい方）でソート
    # これにより、どちらかの分布で重要なラベルが上位に表示される
    label_max_freq = {
        label: max(ref_dist.get(label, 0), cur_dist.get(label, 0))
        for label in all_labels
    }
    sorted_labels = sorted(label_max_freq.keys(), key=lambda x: label_max_freq[x], reverse=True)

    # 表示数制限
    if len(sorted_labels) > max_labels:
        display_labels = sorted_labels[:max_labels]
        st.caption(f"上位 {max_labels} 件を表示（全 {len(sorted_labels)} 件）")
    else:
        display_labels = sorted_labels

    # データフレーム作成
    comparison_data = []
    for label in display_labels:
        ref_pct = ref_dist.get(label, 0) * 100
        cur_pct = cur_dist.get(label, 0) * 100
        diff = cur_pct - ref_pct

        comparison_data.append({
            "ラベル": str(label)[:20] + ("..." if len(str(label)) > 20 else ""),
            "基準 (%)": round(ref_pct, 1),
            "現在 (%)": round(cur_pct, 1),
            "変化": f"{diff:+.1f}",
        })

    if comparison_data:
        df_comparison = pd.DataFrame(comparison_data)

        # テーブル表示
        st.dataframe(
            df_comparison,
            use_container_width=True,
            hide_index=True,
            column_config={
                "変化": st.column_config.TextColumn(
                    "変化",
                    help="現在 - 基準 の差分",
                ),
            }
        )

        # Altairでグループ化棒グラフ（横並び）
        chart_data = []
        for label in display_labels:
            label_str = str(label)[:20] + ("..." if len(str(label)) > 20 else "")
            chart_data.append({
                "ラベル": label_str,
                "比率 (%)": ref_dist.get(label, 0) * 100,
                "データ": "基準",
            })
            chart_data.append({
                "ラベル": label_str,
                "比率 (%)": cur_dist.get(label, 0) * 100,
                "データ": "現在",
            })

        chart_df = pd.DataFrame(chart_data)

        # ラベルの順序を維持
        label_order = [str(l)[:20] + ("..." if len(str(l)) > 20 else "") for l in display_labels]

        chart = alt.Chart(chart_df).mark_bar().encode(
            x=alt.X("ラベル:N", sort=label_order, title="ラベル"),
            y=alt.Y("比率 (%):Q", title="比率 (%)"),
            color=alt.Color("データ:N", scale=alt.Scale(
                domain=["基準", "現在"],
                range=["#4a90d9", "#e45756"]
            )),
            xOffset="データ:N",  # これで横並びになる
        ).properties(
            height=300
        )

        st.altair_chart(chart, use_container_width=True)
