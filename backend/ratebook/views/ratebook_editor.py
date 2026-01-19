"""
Ratebook Editor Tab - レートブック編集UI

Phase 2: レートブック（料率表）の作成・編集機能
"""

import streamlit as st
import pandas as pd
import numpy as np
from typing import Optional
import json
import io
import sys
from pathlib import Path

# パス追加
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from lib import get_supabase_client
from ratebook.lib.pricing import Ratebook, RateFactor, PricingEngine
from ratebook.lib.database import RatebookDB


def render_ratebook_editor_tab():
    """Ratebook Editor タブをレンダリング"""
    st.header("Ratebook Editor")
    st.caption("レートブック（料率表）の作成・編集")

    # セッション状態の初期化
    _init_ratebook_session()

    # 現在のレートブックを表示（読み込み済みの場合）
    if st.session_state.ratebook is not None:
        _render_current_ratebook_summary()
        st.divider()

    # エディターモード選択
    mode = st.radio(
        "モード",
        ["編集", "新規作成", "DB読込", "インポート"],
        horizontal=True,
        key="rb_editor_mode",
    )

    st.divider()

    if mode == "編集":
        _render_edit_mode()
    elif mode == "新規作成":
        _render_create_mode()
    elif mode == "DB読込":
        _render_db_load_mode()
    else:
        _render_import_mode()


def _render_current_ratebook_summary():
    """現在のレートブックのサマリーを表示"""
    ratebook = st.session_state.ratebook

    st.subheader(f"📋 {ratebook.name}")

    # 基本情報
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("基準価格", f"¥{ratebook.base_price:,.0f}")
    with col2:
        st.metric("因子数", len(ratebook.factors))
    with col3:
        st.metric("バージョン", f"v{ratebook.version}")
    with col4:
        total_categories = sum(len(f.categories) for f in ratebook.factors)
        st.metric("総カテゴリ数", total_categories)

    # レート係数一覧（折りたたみ）
    with st.expander("📊 レート係数一覧", expanded=True):
        for factor in ratebook.factors:
            st.markdown(f"**{factor.name}**")
            rates_df = pd.DataFrame({
                "カテゴリ": factor.categories,
                "レート係数": [factor.rates.get(c, 1.0) for c in factor.categories],
            })
            st.dataframe(
                rates_df,
                hide_index=True,
                use_container_width=True,
                height=min(150, 35 + 35 * len(factor.categories)),
            )


def _init_ratebook_session():
    """レートブック関連のセッション状態を初期化"""
    if "ratebook" not in st.session_state:
        st.session_state.ratebook = None
    if "ratebook_id" not in st.session_state:
        st.session_state.ratebook_id = None
    if "ratebook_factors" not in st.session_state:
        st.session_state.ratebook_factors = []


def _render_db_load_mode():
    """DB読み込みモード"""
    st.subheader("DBからレートブックを読み込み")

    supabase = get_supabase_client()
    if not supabase:
        st.warning("Supabaseに接続されていません")
        return

    db = RatebookDB(supabase)
    ratebooks = db.get_ratebooks()

    if not ratebooks:
        st.info("保存されたレートブックがありません")
        return

    # レートブック一覧
    st.markdown("**保存済みレートブック**")

    for rb in ratebooks:
        col1, col2, col3, col4 = st.columns([3, 1, 1, 1])

        with col1:
            st.markdown(f"**{rb['name']}** (v{rb['version']})")
        with col2:
            st.caption(f"¥{rb['base_price']:,.0f}")
        with col3:
            if st.button("読込", key=f"rb_load_{rb['id']}"):
                loaded = db.get_ratebook(rb["id"])
                if loaded:
                    st.session_state.ratebook = loaded
                    st.session_state.ratebook_id = rb["id"]
                    st.success(f"'{rb['name']}' を読み込みました")
                    st.rerun()
        with col4:
            if st.button("削除", key=f"rb_del_{rb['id']}", type="secondary"):
                if db.delete_ratebook(rb["id"]):
                    st.success("削除しました")
                    st.rerun()


def _render_create_mode():
    """新規作成モード"""
    st.subheader("新規レートブック作成")

    col1, col2 = st.columns([1, 1])

    with col1:
        # 基本情報
        st.markdown("**基本情報**")
        rb_name = st.text_input(
            "レートブック名",
            value="New Ratebook",
            key="rb_new_name",
        )
        base_price = st.number_input(
            "基準価格 (Base Price)",
            min_value=0.0,
            value=10000.0,
            step=100.0,
            key="rb_base_price",
            help="すべてのレート係数が1.0のときの価格",
        )

    with col2:
        # 因子数の設定
        st.markdown("**因子設定**")
        num_factors = st.number_input(
            "因子数",
            min_value=1,
            max_value=10,
            value=2,
            key="rb_num_factors",
        )

    st.divider()

    # 因子の定義
    st.markdown("**因子の定義**")

    factors_data = []
    for i in range(int(num_factors)):
        with st.expander(f"因子 {i + 1}", expanded=(i == 0)):
            factor_data = _render_factor_input(i)
            if factor_data:
                factors_data.append(factor_data)

    st.divider()

    # 作成ボタン
    if st.button("レートブックを作成", type="primary", key="rb_create_btn"):
        if not rb_name:
            st.error("レートブック名を入力してください")
            return

        if not factors_data:
            st.error("少なくとも1つの因子を定義してください")
            return

        # レートブックを作成
        ratebook = Ratebook(name=rb_name, base_price=base_price)
        for fd in factors_data:
            factor = RateFactor(
                name=fd["name"],
                categories=fd["categories"],
                rates=fd["rates"],
            )
            ratebook.add_factor(factor)

        st.session_state.ratebook = ratebook
        st.success(f"レートブック '{rb_name}' を作成しました！")
        st.rerun()


def _render_factor_input(index: int) -> Optional[dict]:
    """因子入力フォームをレンダリング"""
    col1, col2 = st.columns([1, 2])

    with col1:
        factor_name = st.text_input(
            "因子名",
            value=f"factor_{index + 1}",
            key=f"rb_factor_name_{index}",
            help="例: age_group, region, vehicle_type",
        )

        categories_input = st.text_area(
            "カテゴリ（1行に1つ）",
            value="category_1\ncategory_2\ncategory_3",
            key=f"rb_factor_cats_{index}",
            height=100,
            help="各カテゴリを改行で区切って入力",
        )

    categories = [c.strip() for c in categories_input.split("\n") if c.strip()]

    with col2:
        st.markdown("**レート係数**")
        rates = {}

        if categories:
            # 各カテゴリのレート係数を入力
            rate_cols = st.columns(min(len(categories), 4))
            for j, cat in enumerate(categories):
                with rate_cols[j % len(rate_cols)]:
                    rate = st.number_input(
                        cat,
                        min_value=0.01,
                        max_value=10.0,
                        value=1.0,
                        step=0.01,
                        key=f"rb_rate_{index}_{j}",
                        format="%.2f",
                    )
                    rates[cat] = rate

    if factor_name and categories:
        return {
            "name": factor_name,
            "categories": categories,
            "rates": rates,
        }
    return None


def _render_edit_mode():
    """編集モード"""
    st.subheader("レートブック編集")

    if st.session_state.ratebook is None:
        st.warning("編集するレートブックがありません。新規作成またはインポートしてください。")
        return

    ratebook = st.session_state.ratebook

    # 基本情報の表示・編集
    col1, col2, col3 = st.columns([2, 1, 1])

    with col1:
        st.markdown(f"**レートブック名:** {ratebook.name}")
    with col2:
        st.metric("基準価格", f"¥{ratebook.base_price:,.0f}")
    with col3:
        st.metric("因子数", len(ratebook.factors))

    st.divider()

    # 因子ごとの編集
    st.markdown("**因子別レート係数**")

    updated = False
    for factor in ratebook.factors:
        with st.expander(f"📊 {factor.name} ({len(factor.categories)} カテゴリ)", expanded=True):
            # レート係数をDataFrameで表示・編集
            df = pd.DataFrame({
                "カテゴリ": factor.categories,
                "レート係数": [factor.rates.get(c, 1.0) for c in factor.categories],
            })

            edited_df = st.data_editor(
                df,
                key=f"rb_edit_{factor.name}",
                hide_index=True,
                column_config={
                    "カテゴリ": st.column_config.TextColumn(
                        "カテゴリ",
                        disabled=True,
                    ),
                    "レート係数": st.column_config.NumberColumn(
                        "レート係数",
                        min_value=0.01,
                        max_value=10.0,
                        step=0.01,
                        format="%.2f",
                    ),
                },
                use_container_width=True,
            )

            # 変更を検出して更新
            for idx, row in edited_df.iterrows():
                cat = row["カテゴリ"]
                new_rate = row["レート係数"]
                if factor.rates.get(cat) != new_rate:
                    factor.rates[cat] = new_rate
                    updated = True

    if updated:
        st.success("レート係数を更新しました")

    st.divider()

    # 価格シミュレーション
    _render_price_simulation(ratebook)

    st.divider()

    # エクスポート
    _render_export_section(ratebook)


def _render_price_simulation(ratebook: Ratebook):
    """価格シミュレーションセクション"""
    st.subheader("価格シミュレーション")

    engine = PricingEngine(ratebook)

    # 顧客属性の入力
    customer = {}
    cols = st.columns(len(ratebook.factors))

    for i, factor in enumerate(ratebook.factors):
        with cols[i]:
            selected = st.selectbox(
                factor.name,
                options=factor.categories,
                key=f"rb_sim_{factor.name}",
            )
            customer[factor.name] = selected

    # 価格計算
    price = engine.calculate_price(customer)

    # 結果表示
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("基準価格", f"¥{ratebook.base_price:,.0f}")
    with col2:
        multiplier = price / ratebook.base_price
        st.metric("総乗率", f"{multiplier:.2f}x")
    with col3:
        st.metric("計算価格", f"¥{price:,.0f}", delta=f"{(multiplier - 1) * 100:+.1f}%")

    # 内訳表示
    with st.expander("計算内訳"):
        breakdown = []
        for factor in ratebook.factors:
            cat = customer.get(factor.name)
            rate = factor.rates.get(cat, 1.0)
            breakdown.append({
                "因子": factor.name,
                "カテゴリ": cat,
                "レート係数": rate,
            })
        st.dataframe(pd.DataFrame(breakdown), hide_index=True, use_container_width=True)


def _render_export_section(ratebook: Ratebook):
    """エクスポートセクション"""
    st.subheader("保存 / エクスポート")

    # DB保存
    supabase = get_supabase_client()
    if supabase:
        col_save1, col_save2 = st.columns(2)
        with col_save1:
            if st.button("💾 DBに保存", type="primary", key="rb_save_db"):
                db = RatebookDB(supabase)
                if st.session_state.ratebook_id:
                    # 更新
                    result = db.update_ratebook(st.session_state.ratebook_id, ratebook)
                    if result:
                        st.success(f"レートブック '{ratebook.name}' を更新しました (v{result['version']})")
                    else:
                        st.error("更新に失敗しました")
                else:
                    # 新規保存
                    result = db.save_ratebook(ratebook)
                    if result:
                        st.session_state.ratebook_id = result["id"]
                        st.success(f"レートブック '{ratebook.name}' を保存しました")
                    else:
                        st.error("保存に失敗しました")
        with col_save2:
            if st.session_state.ratebook_id:
                st.caption(f"ID: {st.session_state.ratebook_id[:8]}...")
    else:
        st.info("💡 DBに保存するにはSupabase接続が必要です")

    st.divider()

    # ファイルエクスポート
    st.markdown("**ファイルエクスポート**")
    col1, col2, col3 = st.columns(3)

    with col1:
        # JSON形式
        json_data = json.dumps(ratebook.to_dict(), ensure_ascii=False, indent=2)
        st.download_button(
            "📄 JSONでダウンロード",
            data=json_data,
            file_name=f"{ratebook.name}.json",
            mime="application/json",
            key="rb_export_json",
        )

    with col2:
        # CSV形式（レート係数一覧）
        csv_data = _ratebook_to_csv(ratebook)
        st.download_button(
            "📊 CSVでダウンロード",
            data=csv_data,
            file_name=f"{ratebook.name}_rates.csv",
            mime="text/csv",
            key="rb_export_csv",
        )

    with col3:
        # Excel形式
        excel_data = _ratebook_to_excel(ratebook)
        st.download_button(
            "📑 Excelでダウンロード",
            data=excel_data,
            file_name=f"{ratebook.name}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key="rb_export_excel",
        )


def _render_import_mode():
    """インポートモード"""
    st.subheader("レートブックのインポート")

    import_type = st.radio(
        "インポート形式",
        ["JSON", "CSV"],
        horizontal=True,
        key="rb_import_type",
    )

    if import_type == "JSON":
        _render_json_import()
    else:
        _render_csv_import()


def _render_json_import():
    """JSONインポート"""
    uploaded = st.file_uploader(
        "JSONファイルをアップロード",
        type=["json"],
        key="rb_import_json_file",
    )

    if uploaded:
        try:
            data = json.load(uploaded)
            ratebook = Ratebook.from_dict(data)

            st.success(f"レートブック '{ratebook.name}' を読み込みました")

            # プレビュー
            st.markdown("**プレビュー**")
            st.json(data)

            if st.button("インポート実行", type="primary", key="rb_import_json_btn"):
                st.session_state.ratebook = ratebook
                st.success("インポート完了！")
                st.rerun()

        except Exception as e:
            st.error(f"読み込みエラー: {e}")


def _render_csv_import():
    """CSVインポート"""
    st.markdown("""
    **CSV形式の仕様:**
    - 列: `factor`, `category`, `rate`
    - 1行目はヘッダー
    """)

    uploaded = st.file_uploader(
        "CSVファイルをアップロード",
        type=["csv"],
        key="rb_import_csv_file",
    )

    col1, col2 = st.columns(2)
    with col1:
        rb_name = st.text_input(
            "レートブック名",
            value="Imported Ratebook",
            key="rb_import_csv_name",
        )
    with col2:
        base_price = st.number_input(
            "基準価格",
            min_value=0.0,
            value=10000.0,
            step=100.0,
            key="rb_import_csv_base",
        )

    if uploaded:
        try:
            df = pd.read_csv(uploaded)

            # 必要な列のチェック
            required_cols = ["factor", "category", "rate"]
            missing = [c for c in required_cols if c not in df.columns]
            if missing:
                st.error(f"必要な列がありません: {missing}")
                return

            st.markdown("**プレビュー**")
            st.dataframe(df, hide_index=True, use_container_width=True)

            if st.button("インポート実行", type="primary", key="rb_import_csv_btn"):
                ratebook = _csv_to_ratebook(df, rb_name, base_price)
                st.session_state.ratebook = ratebook
                st.success(f"レートブック '{rb_name}' をインポートしました！")
                st.rerun()

        except Exception as e:
            st.error(f"読み込みエラー: {e}")


def _ratebook_to_csv(ratebook: Ratebook) -> str:
    """レートブックをCSV形式に変換"""
    rows = []
    for factor in ratebook.factors:
        for cat in factor.categories:
            rows.append({
                "factor": factor.name,
                "category": cat,
                "rate": factor.rates.get(cat, 1.0),
            })
    df = pd.DataFrame(rows)
    return df.to_csv(index=False)


def _ratebook_to_excel(ratebook: Ratebook) -> bytes:
    """レートブックをExcel形式に変換"""
    output = io.BytesIO()

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        # サマリーシート
        summary_df = pd.DataFrame({
            "項目": ["レートブック名", "基準価格", "因子数", "バージョン"],
            "値": [ratebook.name, ratebook.base_price, len(ratebook.factors), ratebook.version],
        })
        summary_df.to_excel(writer, sheet_name="Summary", index=False)

        # レート係数シート
        rates_df = pd.DataFrame(_get_rates_list(ratebook))
        rates_df.to_excel(writer, sheet_name="Rates", index=False)

        # 因子ごとのシート
        for factor in ratebook.factors:
            factor_df = pd.DataFrame({
                "カテゴリ": factor.categories,
                "レート係数": [factor.rates.get(c, 1.0) for c in factor.categories],
            })
            sheet_name = factor.name[:31]  # Excel sheet name limit
            factor_df.to_excel(writer, sheet_name=sheet_name, index=False)

    return output.getvalue()


def _get_rates_list(ratebook: Ratebook) -> list[dict]:
    """レート係数のリストを取得"""
    rows = []
    for factor in ratebook.factors:
        for cat in factor.categories:
            rows.append({
                "factor": factor.name,
                "category": cat,
                "rate": factor.rates.get(cat, 1.0),
            })
    return rows


def _csv_to_ratebook(df: pd.DataFrame, name: str, base_price: float) -> Ratebook:
    """CSVデータからレートブックを作成"""
    ratebook = Ratebook(name=name, base_price=base_price)

    # 因子ごとにグループ化
    for factor_name, group in df.groupby("factor"):
        categories = group["category"].tolist()
        rates = dict(zip(group["category"], group["rate"]))
        factor = RateFactor(
            name=str(factor_name),
            categories=categories,
            rates=rates,
        )
        ratebook.add_factor(factor)

    return ratebook
