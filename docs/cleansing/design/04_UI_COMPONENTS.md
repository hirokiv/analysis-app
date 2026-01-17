# UI設計 詳細設計書

## 概要

StreamlitベースのデータクレンジングアプリケーションのUI設計。

---

## 画面構成

```
┌─────────────────────────────────────────────────────────────┐
│  [Logo] Data Cleansing App              [Project: ▼ Sample] │
├──────────────┬──────────────────────────────────────────────┤
│              │                                              │
│  サイドバー    │               メインエリア                    │
│              │                                              │
│  - データ読込  │  ┌──────┬──────┬──────┬──────┐              │
│  - 変換操作   │  │Overview│Workspace│Drift│Export│          │
│  - レシピ履歴  │  └──────┴──────┴──────┴──────┘              │
│              │                                              │
│              │  [タブコンテンツ]                              │
│              │                                              │
└──────────────┴──────────────────────────────────────────────┘
```

---

## タブ構成

| タブ | 機能 | 優先度 |
|------|------|--------|
| **Overview** | データプロファイリング・統計表示 | Phase 1 |
| **Workspace** | データグリッド・変換操作 | Phase 1 |
| **Drift** | ドリフト検出・比較 | Phase 2 |
| **Export** | エクスポート・レシピ保存 | Phase 1 |

---

## 詳細画面設計

### 1. Overview タブ

**目的:** データの現状を素早く把握

```
┌──────────────────────────────────────────────────────────────┐
│ Overview                                                      │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌─ 基本情報 ─────────────────────────────────────────────┐  │
│  │ 行数: 1,200    列数: 5    ファイル: data_2025.csv     │  │
│  │ アップロード: 2025-01-15 10:30                        │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌─ データ品質サマリー ────────────────────────────────────┐  │
│  │                                                        │  │
│  │  欠損率   [████████░░] 8.5%                           │  │
│  │  重複行   [░░░░░░░░░░] 0.0%                           │  │
│  │  一意性   [██████████] 100% (user_id)                 │  │
│  │                                                        │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌─ 列別統計 ──────────────────────────────────────────────┐  │
│  │                                                        │  │
│  │  列名      型       欠損   ユニーク   分布              │  │
│  │  ────────────────────────────────────────────────────  │  │
│  │  user_id   int64    0%     1200      [histogram]      │  │
│  │  pref      object   0%     5         [bar chart]      │  │
│  │  device    object   0%     5         [bar chart]      │  │
│  │  plan      object   0%     3         [bar chart]      │  │
│  │                                                        │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
│  [ ydata-profiling詳細レポートを表示 ]                       │
│                                                              │
└──────────────────────────────────────────────────────────────┘
```

**Streamlit実装:**
```python
def render_overview_tab():
    st.header("Overview")

    df = st.session_state.cleansing_df

    # 基本情報
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("行数", f"{len(df):,}")
    with col2:
        st.metric("列数", len(df.columns))
    with col3:
        st.metric("欠損セル", f"{df.isnull().sum().sum():,}")

    # データ品質メトリクス
    st.subheader("データ品質")
    missing_rate = df.isnull().mean().mean() * 100
    st.progress(missing_rate / 100, text=f"欠損率: {missing_rate:.1f}%")

    # 列別統計
    st.subheader("列別統計")
    stats_df = create_column_stats(df)
    st.dataframe(stats_df, use_container_width=True)

    # プロファイリングレポート
    if st.button("詳細プロファイリングを実行"):
        with st.spinner("分析中..."):
            profile = generate_profile(df)
            st.components.v1.html(profile.to_html(), height=800, scrolling=True)
```

---

### 2. Workspace タブ

**目的:** データの確認と変換操作

```
┌──────────────────────────────────────────────────────────────┐
│ Workspace                                        [Undo] [Redo]│
├──────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌─ 変換パネル (サイドバー展開) ─────────────────────────────┐  │
│  │                                                        │  │
│  │  操作: [▼ 値の置換 (Replace)]                         │  │
│  │                                                        │  │
│  │  対象列: [▼ device        ]                           │  │
│  │                                                        │  │
│  │  元の値: [sp              ]                           │  │
│  │  新しい値: [Mobile          ]                         │  │
│  │                                                        │  │
│  │  プレビュー: 360行が影響を受けます                      │  │
│  │                                                        │  │
│  │  [      適用      ]                                   │  │
│  │                                                        │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌─ データグリッド ─────────────────────────────────────────┐  │
│  │                                                        │  │
│  │  [Filter] [Sort] [Columns]           Showing 1-20 of 1200│  │
│  │                                                        │  │
│  │  user_id │ pref     │ device  │ plan  │ year          │  │
│  │  ────────┼──────────┼─────────┼───────┼───────        │  │
│  │  1001    │ Tokyo-to │ sp      │ Pro   │ 2025          │  │
│  │  1002    │ Osaka    │ Desktop │ Pro   │ 2025          │  │
│  │  1003    │ Hokkaido │ PC      │ Pro   │ 2025          │  │
│  │  ...                                                   │  │
│  │                                                        │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌─ レシピ履歴 ──────────────────────────────────────────────┐  │
│  │  1. replace: device (sp → Mobile) - 360行             │  │
│  │  2. replace: device (PC → Desktop) - 240行 [削除]     │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
└──────────────────────────────────────────────────────────────┘
```

**Streamlit実装:**
```python
def render_workspace_tab():
    st.header("Workspace")

    # Undo/Redo ボタン
    col1, col2, col3 = st.columns([1, 1, 8])
    with col1:
        if st.button("↩ Undo", disabled=not st.session_state.df_history):
            undo_last()
            st.rerun()
    with col2:
        st.button("↪ Redo", disabled=True)  # Phase2で実装

    # 変換パネル
    with st.expander("変換操作", expanded=True):
        render_transform_panel()

    # データグリッド
    st.subheader("データプレビュー")
    render_data_grid()

    # レシピ履歴
    st.subheader("変換履歴（レシピ）")
    render_recipe_history()


def render_transform_panel():
    """変換操作パネル"""
    df = st.session_state.cleansing_df

    action = st.selectbox(
        "操作",
        ["値の置換 (Replace)", "欠損値埋め (FillNA)", "列削除 (Drop)", "型変換 (Cast)"]
    )

    if action == "値の置換 (Replace)":
        col = st.selectbox("対象列", df.columns)
        unique_vals = df[col].dropna().unique()[:20]

        old_val = st.selectbox("元の値", unique_vals)
        new_val = st.text_input("新しい値")

        # プレビュー
        affected = (df[col] == old_val).sum()
        st.info(f"プレビュー: {affected:,}行が影響を受けます")

        if st.button("適用", type="primary"):
            step = {
                "action": "replace",
                "column": col,
                "params": {"old": old_val, "new": new_val}
            }
            apply_and_record(step)
            st.success(f"置換完了: {affected}行を更新しました")
            st.rerun()

    elif action == "欠損値埋め (FillNA)":
        # 欠損がある列のみ表示
        cols_with_null = [c for c in df.columns if df[c].isnull().any()]
        col = st.selectbox("対象列", cols_with_null if cols_with_null else df.columns)

        method = st.selectbox("方法", ["固定値", "平均値", "中央値", "最頻値", "前方埋め", "後方埋め"])

        if method == "固定値":
            fill_value = st.text_input("埋める値")
            params = {"method": "value", "value": fill_value}
        else:
            method_map = {"平均値": "mean", "中央値": "median", "最頻値": "mode", "前方埋め": "ffill", "後方埋め": "bfill"}
            params = {"method": method_map[method]}

        null_count = df[col].isnull().sum()
        st.info(f"プレビュー: {null_count:,}件の欠損値を埋めます")

        if st.button("適用", type="primary"):
            step = {"action": "fillna", "column": col, "params": params}
            apply_and_record(step)
            st.rerun()


def render_data_grid():
    """AgGridによるデータグリッド表示"""
    from st_aggrid import AgGrid, GridOptionsBuilder

    df = st.session_state.cleansing_df

    gb = GridOptionsBuilder.from_dataframe(df)
    gb.configure_pagination(paginationAutoPageSize=True)
    gb.configure_default_column(filterable=True, sorteable=True)
    grid_options = gb.build()

    AgGrid(
        df,
        gridOptions=grid_options,
        height=400,
        fit_columns_on_grid_load=True
    )


def render_recipe_history():
    """レシピ履歴表示"""
    steps = st.session_state.recipe_manager.steps

    if not steps:
        st.info("まだ変換操作がありません")
        return

    for step in steps:
        col1, col2 = st.columns([8, 1])
        with col1:
            desc = format_step_description(step)
            st.text(f"{step['id']}. {desc}")
        with col2:
            if st.button("×", key=f"del_{step['id']}"):
                st.session_state.recipe_manager.remove_step(step["id"])
                st.rerun()
```

---

### 3. Drift タブ

**目的:** 基準データとの差異を検出・可視化

```
┌──────────────────────────────────────────────────────────────┐
│ Drift Detection                                              │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌─ データ選択 ─────────────────────────────────────────────┐  │
│  │  現在データ:  [▼ data_2025_dirty.csv  ] ✓ 読込済        │  │
│  │  基準データ:  [▼ data_2024_reference.csv] ✓ 読込済      │  │
│  │                                                        │  │
│  │  [    ドリフト検出を実行    ]                           │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌─ 検出結果サマリー ────────────────────────────────────────┐  │
│  │                                                        │  │
│  │  🔴 CRITICAL: 重大な変化が検出されました                │  │
│  │                                                        │  │
│  │  • 分析列数: 4                                         │  │
│  │  • 問題検出列: 3 (pref, device, plan)                  │  │
│  │  • 新規ラベル: 4個                                     │  │
│  │  • 消失ラベル: 1個                                     │  │
│  │                                                        │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌─ 列別詳細 ────────────────────────────────────────────────┐  │
│  │                                                        │  │
│  │  [pref] [device] [plan]                                │  │
│  │                                                        │  │
│  │  ── pref ──────────────────────────────────────────    │  │
│  │  🔴 CRITICAL (PSI: 0.35)                               │  │
│  │                                                        │  │
│  │  新規ラベル: Tokyo-to, Hokkaido                        │  │
│  │  消失ラベル: Tokyo                                     │  │
│  │  表記ゆれ候補: Tokyo-to ≈ Tokyo (77%)                  │  │
│  │                                                        │  │
│  │  [分布比較グラフ]                                       │  │
│  │    Tokyo     ████████ 40% → ░░░░░░░░  0%              │  │
│  │    Tokyo-to  ░░░░░░░░  0% → ███████  35%              │  │
│  │    Osaka     ██████   30% → ██████   30%              │  │
│  │    ...                                                 │  │
│  │                                                        │  │
│  │  [マッピング提案を適用]                                  │  │
│  │                                                        │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
└──────────────────────────────────────────────────────────────┘
```

**Streamlit実装:**
```python
def render_drift_tab():
    st.header("Drift Detection")

    # データ選択
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("現在データ")
        if st.session_state.cleansing_df is not None:
            st.success(f"✓ {len(st.session_state.cleansing_df):,}行")
        else:
            st.warning("未読み込み")

    with col2:
        st.subheader("基準データ")
        ref_file = st.file_uploader("基準データをアップロード", type=["csv"])
        if ref_file:
            st.session_state.cleansing_df_reference = pd.read_csv(ref_file)
            st.success(f"✓ {len(st.session_state.cleansing_df_reference):,}行")

    # 検出実行
    if st.button("ドリフト検出を実行", type="primary"):
        if st.session_state.cleansing_df_reference is None:
            st.error("基準データを読み込んでください")
            return

        with st.spinner("分析中..."):
            detector = DriftDetector(
                st.session_state.cleansing_df_reference,
                st.session_state.cleansing_df
            )
            report = detector.detect_all()
            st.session_state.drift_report = report

    # 結果表示
    if "drift_report" in st.session_state:
        render_drift_results(st.session_state.drift_report)


def render_drift_results(report: DriftReport):
    """ドリフト検出結果の表示"""

    # サマリー
    if report.alert_level == "critical":
        st.error(f"🔴 CRITICAL: 重大な変化が検出されました")
    elif report.alert_level == "warning":
        st.warning(f"🟡 WARNING: 変化が検出されました")
    else:
        st.success(f"🟢 OK: 大きな変化はありません")

    # メトリクス
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("分析列数", report.summary["columns_analyzed"])
    with col2:
        st.metric("問題検出列", report.summary["columns_with_drift"])
    with col3:
        st.metric("新規ラベル", report.summary["total_new_labels"])

    # 列別詳細
    st.subheader("列別詳細")

    tabs = st.tabs(list(report.column_reports.keys()))
    for tab, (col, col_report) in zip(tabs, report.column_reports.items()):
        with tab:
            render_column_drift_report(col, col_report)


def render_column_drift_report(column: str, report: ColumnDriftReport):
    """列単位のドリフトレポート表示"""

    # アラートレベル
    level_emoji = {"critical": "🔴", "warning": "🟡", "info": "🟢"}
    st.markdown(f"### {level_emoji[report.alert_level]} {report.alert_level.upper()} (PSI: {report.psi_score:.3f})")

    # アラート一覧
    for alert in report.alerts:
        st.markdown(f"- {alert}")

    # 分布比較グラフ
    st.subheader("分布比較")
    fig = create_distribution_comparison_chart(
        report.reference_dist,
        report.current_dist,
        column
    )
    st.plotly_chart(fig, use_container_width=True)

    # マッピング提案
    if report.similar_pairs:
        st.subheader("マッピング提案")
        for new_label, ref_label, score in report.similar_pairs:
            col1, col2, col3 = st.columns([3, 1, 3])
            with col1:
                st.text(new_label)
            with col2:
                st.text(f"→ ({score:.0%})")
            with col3:
                st.text(ref_label)

        if st.button(f"{column}のマッピングを適用"):
            mappings = {p[0]: p[1] for p in report.similar_pairs}
            step = {
                "action": "apply_mapping",
                "column": column,
                "params": {"mappings": mappings}
            }
            apply_and_record(step)
            st.success("マッピングを適用しました")
            st.rerun()
```

---

### 4. Export タブ

**目的:** 処理済みデータとレシピの出力

```
┌──────────────────────────────────────────────────────────────┐
│ Export                                                        │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌─ 処理サマリー ────────────────────────────────────────────┐  │
│  │                                                        │  │
│  │  入力行数:   1,200                                     │  │
│  │  出力行数:   1,150  (50行削除)                         │  │
│  │  変換ステップ: 5                                       │  │
│  │  影響セル:   2,340                                     │  │
│  │                                                        │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌─ データエクスポート ──────────────────────────────────────┐  │
│  │                                                        │  │
│  │  ファイル名: [cleaned_data_2025    ] .csv              │  │
│  │                                                        │  │
│  │  [  📥 CSVダウンロード  ]                              │  │
│  │                                                        │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌─ レシピ保存 ──────────────────────────────────────────────┐  │
│  │                                                        │  │
│  │  レシピ名: [2025年度クレンジング  ]                     │  │
│  │  説明:    [年次データの標準化処理 ]                     │  │
│  │                                                        │  │
│  │  [  💾 Supabaseに保存  ]  [  📥 JSONダウンロード  ]    │  │
│  │                                                        │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌─ レシピ内容プレビュー ────────────────────────────────────┐  │
│  │                                                        │  │
│  │  {                                                     │  │
│  │    "version": "1.0",                                   │  │
│  │    "steps": [                                          │  │
│  │      {"id": 1, "action": "replace", ...},              │  │
│  │      {"id": 2, "action": "apply_mapping", ...}         │  │
│  │    ]                                                   │  │
│  │  }                                                     │  │
│  │                                                        │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
└──────────────────────────────────────────────────────────────┘
```

**Streamlit実装:**
```python
def render_export_tab():
    st.header("Export")

    df = st.session_state.cleansing_df
    df_original = st.session_state.cleansing_df_original
    recipe = st.session_state.recipe_manager

    # サマリー
    st.subheader("処理サマリー")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("入力行数", f"{len(df_original):,}" if df_original is not None else "-")
    with col2:
        st.metric("出力行数", f"{len(df):,}")
    with col3:
        st.metric("変換ステップ", len(recipe.steps))

    st.divider()

    # データエクスポート
    st.subheader("データエクスポート")

    filename = st.text_input("ファイル名", value="cleaned_data")

    csv_data = df.to_csv(index=False).encode('utf-8')
    st.download_button(
        label="📥 CSVダウンロード",
        data=csv_data,
        file_name=f"{filename}.csv",
        mime="text/csv"
    )

    st.divider()

    # レシピ保存
    st.subheader("レシピ保存")

    recipe_name = st.text_input("レシピ名", value=f"recipe_{datetime.now().strftime('%Y%m%d')}")
    recipe_desc = st.text_area("説明", height=80)

    col1, col2 = st.columns(2)

    with col1:
        if st.button("💾 Supabaseに保存", type="primary"):
            db = get_cleansing_db()
            if db:
                result = db.save_recipe(
                    project_id=st.session_state.cleansing_project_id,
                    name=recipe_name,
                    steps=recipe.steps,
                    description=recipe_desc
                )
                if result:
                    st.success(f"レシピを保存しました (v{result['version']})")
            else:
                st.error("Supabase未接続")

    with col2:
        recipe_json = json.dumps({
            "name": recipe_name,
            "description": recipe_desc,
            "version": "1.0",
            "created_at": datetime.now().isoformat(),
            "steps": recipe.steps
        }, indent=2, ensure_ascii=False)

        st.download_button(
            label="📥 JSONダウンロード",
            data=recipe_json.encode('utf-8'),
            file_name=f"{recipe_name}.json",
            mime="application/json"
        )

    # レシピプレビュー
    with st.expander("レシピ内容プレビュー"):
        st.json(recipe.steps)
```

---

## サイドバー設計

```python
def render_sidebar():
    """サイドバー"""
    with st.sidebar:
        st.title("🧹 Data Cleansing")

        # プロジェクト選択
        st.subheader("プロジェクト")
        projects = get_projects()
        project_names = ["新規作成..."] + [p["name"] for p in projects]
        selected = st.selectbox("選択", project_names, label_visibility="collapsed")

        if selected == "新規作成...":
            new_name = st.text_input("プロジェクト名")
            if st.button("作成") and new_name:
                create_project(new_name)
                st.rerun()

        st.divider()

        # データ読み込み
        st.subheader("データ読込")
        uploaded = st.file_uploader("CSVをアップロード", type=["csv"])
        if uploaded:
            df = pd.read_csv(uploaded)
            st.session_state.cleansing_df = df
            st.session_state.cleansing_df_original = df.copy()
            st.success(f"✓ {len(df):,}行を読み込みました")

        # サンプルデータ
        if st.button("📊 サンプルデータを生成"):
            df_2024, df_2025 = generate_sample_data()
            st.session_state.cleansing_df = df_2025
            st.session_state.cleansing_df_original = df_2025.copy()
            st.session_state.cleansing_df_reference = df_2024
            st.success("サンプルデータを生成しました")

        st.divider()

        # 保存済みレシピ
        st.subheader("保存済みレシピ")
        recipes = get_recipes()
        for r in recipes[:5]:
            if st.button(f"📜 {r['name']} (v{r['version']})", key=f"recipe_{r['id']}"):
                load_recipe(r["id"])
                st.rerun()

        st.divider()

        # 接続状態
        if get_supabase_client():
            st.success("🔗 Supabase接続中")
        else:
            st.warning("⚠️ Supabase未接続")
```

---

## 共通コンポーネント

### アラートバッジ

```python
def alert_badge(level: str, text: str):
    """アラートレベルに応じたバッジ表示"""
    colors = {
        "critical": "#ff4b4b",
        "warning": "#ffa500",
        "info": "#00cc00"
    }
    color = colors.get(level, "#808080")
    st.markdown(
        f'<span style="background-color:{color};color:white;padding:2px 8px;border-radius:4px;">{text}</span>',
        unsafe_allow_html=True
    )
```

### 分布比較チャート

```python
import plotly.graph_objects as go

def create_distribution_comparison_chart(
    ref_dist: dict,
    cur_dist: dict,
    column: str
) -> go.Figure:
    """基準/現在の分布比較グラフ"""
    all_labels = sorted(set(ref_dist.keys()) | set(cur_dist.keys()))

    ref_values = [ref_dist.get(l, 0) * 100 for l in all_labels]
    cur_values = [cur_dist.get(l, 0) * 100 for l in all_labels]

    fig = go.Figure()

    fig.add_trace(go.Bar(
        name='基準 (Reference)',
        x=all_labels,
        y=ref_values,
        marker_color='lightblue'
    ))

    fig.add_trace(go.Bar(
        name='現在 (Current)',
        x=all_labels,
        y=cur_values,
        marker_color='coral'
    ))

    fig.update_layout(
        title=f"{column} - 分布比較",
        xaxis_title="カテゴリ",
        yaxis_title="割合 (%)",
        barmode='group',
        height=300
    )

    return fig
```

---

## セッション状態構造

```python
# 完全なセッション状態定義

st.session_state = {
    # プロジェクト
    "cleansing_project_id": str,
    "cleansing_project": dict,

    # データ
    "cleansing_df": pd.DataFrame,           # 現在のデータ
    "cleansing_df_original": pd.DataFrame,  # 元データ（比較用）
    "cleansing_df_reference": pd.DataFrame, # 基準データ（ドリフト検出用）

    # レシピ
    "recipe_manager": RecipeManager,
    "transform_engine": TransformEngine,
    "df_history": list,  # Undo用履歴

    # ドリフト
    "drift_report": DriftReport,

    # UI状態
    "active_tab": str,
}
```

---

## ファイル構成

```
backend/cleansing/
├── app.py                 # メインアプリ
├── lib/
│   ├── __init__.py
│   ├── database.py        # CleansingDB
│   ├── transforms.py      # TransformEngine
│   ├── recipe.py          # RecipeManager
│   ├── drift.py           # DriftDetector
│   ├── profiling.py       # プロファイリング
│   └── sample_data.py     # サンプルデータ生成
└── views/
    ├── __init__.py
    ├── overview.py        # Overview タブ
    ├── workspace.py       # Workspace タブ
    ├── drift.py           # Drift タブ
    ├── export.py          # Export タブ
    └── components.py      # 共通コンポーネント
```

---

## 次のステップ

1. Supabaseマイグレーション作成
2. lib/モジュール実装
3. views/モジュール実装
4. app.py（メインアプリ）実装
