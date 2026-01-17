"""
Issue Cards - 問題カードと修正オプションの表示
"""

import streamlit as st
import pandas as pd

from ..lib import IssueType, FixRecommender, FixRecommendation, FixRiskLevel, FixExecutor
from .fix_history_ui import init_fix_history, clear_scan_result
from .charts import render_distribution_comparison


def render_issue_card(issue, emoji: str):
    """問題カードの表示"""
    df = st.session_state.cleansing_df

    with st.container():
        col1, col2 = st.columns([1, 5])

        with col1:
            st.markdown(f"### {emoji}")

        with col2:
            st.markdown(f"**{issue.title}** - `{issue.column}`")
            st.caption(issue.description)

            if issue.affected_count > 0:
                rate_str = f" ({issue.affected_rate:.1%})" if issue.affected_rate > 0 else ""
                st.caption(f"影響: {issue.affected_count:,}件{rate_str}")

        # 詳細と修正提案を展開可能なセクションに
        with st.expander("🔧 修正オプションを表示", expanded=False):
            # 詳細情報
            st.markdown("**問題の詳細:**")
            render_issue_details(issue)

            st.divider()

            # 修正提案を生成
            recommender = FixRecommender(df)
            recommendations = recommender.recommend(issue)

            if recommendations:
                st.markdown("**修正オプション:**")
                render_fix_recommendations(issue, recommendations)
            else:
                st.info("この問題に対する自動修正は利用できません")

        st.markdown("---")


def render_fix_recommendations(issue, recommendations: list):
    """修正提案のリストを表示"""
    df = st.session_state.cleansing_df

    risk_emoji = {
        FixRiskLevel.SAFE: "🟢",
        FixRiskLevel.LOW: "🟡",
        FixRiskLevel.MEDIUM: "🟠",
        FixRiskLevel.HIGH: "🔴",
    }
    risk_label = {
        FixRiskLevel.SAFE: "安全",
        FixRiskLevel.LOW: "低リスク",
        FixRiskLevel.MEDIUM: "中リスク",
        FixRiskLevel.HIGH: "高リスク",
    }

    for i, rec in enumerate(recommendations):
        # オプションのコンテナ
        with st.container():
            # タイトル行
            st.markdown(f"{risk_emoji[rec.risk_level]} **{rec.title}** ({risk_label[rec.risk_level]})")
            st.caption(rec.description)

            if rec.estimated_changes > 0:
                st.caption(f"推定変更: ~{rec.estimated_changes}件")

            # ボタン行（プレビューと適用を横並び）
            if rec.operation != "none":
                btn_cols = st.columns([1, 1, 3])

                with btn_cols[0]:
                    # プレビュートグルボタン
                    if rec.can_preview:
                        preview_key = f"show_preview_{rec.fix_id}"
                        is_preview_open = st.session_state.get(preview_key, False)
                        btn_label = "▼ プレビュー" if is_preview_open else "▶ プレビュー"

                        if st.button(btn_label, key=f"toggle_preview_{rec.fix_id}"):
                            st.session_state[preview_key] = not is_preview_open
                            st.rerun()

                with btn_cols[1]:
                    # 適用ボタン
                    if rec.requires_confirmation:
                        if st.button("⚠️ 適用", key=f"apply_{rec.fix_id}", help="確認後に適用"):
                            st.session_state[f"confirm_{rec.fix_id}"] = True
                            st.rerun()
                    else:
                        if st.button("✓ 適用", key=f"apply_{rec.fix_id}", type="primary"):
                            execute_fix(rec)
                            st.success(f"修正を適用しました: {rec.title}")
                            clear_scan_result()
                            st.rerun()

            # プレビュー表示（展開時）
            if rec.can_preview and st.session_state.get(f"show_preview_{rec.fix_id}", False):
                with st.container():
                    show_fix_preview(df, rec)

            # 確認ダイアログ
            if st.session_state.get(f"confirm_{rec.fix_id}"):
                render_confirmation_dialog(rec)

            st.markdown("---")


def show_fix_preview(df: pd.DataFrame, rec: FixRecommendation):
    """修正のプレビューを表示"""
    try:
        executor = FixExecutor(df.copy())
        preview_df = executor.preview(rec, n_rows=10)

        if len(preview_df) > 0:
            st.markdown("**プレビュー（変更前後）:**")
            st.dataframe(preview_df, use_container_width=True, hide_index=True)
        else:
            st.info("変更対象が見つかりません")
    except Exception as e:
        st.error(f"プレビュー生成エラー: {e}")


def render_confirmation_dialog(rec: FixRecommendation):
    """確認ダイアログを表示"""
    st.warning("⚠️ 確認が必要です")

    if rec.confirmation_message:
        st.markdown(rec.confirmation_message)

    col1, col2 = st.columns(2)
    with col1:
        if st.button("✓ 実行", key=f"confirm_yes_{rec.fix_id}", type="primary"):
            execute_fix(rec)
            del st.session_state[f"confirm_{rec.fix_id}"]
            st.success(f"修正を適用しました: {rec.title}")
            clear_scan_result()
            st.rerun()

    with col2:
        if st.button("✗ キャンセル", key=f"confirm_no_{rec.fix_id}"):
            del st.session_state[f"confirm_{rec.fix_id}"]
            st.rerun()


def execute_fix(rec: FixRecommendation):
    """修正を実行"""
    from .workspace import apply_and_record

    init_fix_history()
    history = st.session_state.fix_history

    df_before = st.session_state.cleansing_df.copy()
    executor = FixExecutor(df_before)
    df_after = executor.execute(rec)

    # 履歴に記録
    history.record(
        df_before=df_before,
        df_after=df_after,
        operation=rec.operation,
        column=rec.affected_column,
        params=rec.params,
        description=rec.title
    )

    st.session_state.cleansing_df = df_after

    # レシピに記録
    apply_and_record(rec.operation, rec.affected_column or "", rec.params)


def render_issue_details(issue):
    """問題の詳細情報を表示"""
    details = issue.details

    if issue.issue_type == IssueType.WHITESPACE:
        st.markdown("**空白の種類:**")
        st.write(f"- 先頭空白: {details.get('leading_space', 0)}件")
        st.write(f"- 末尾空白: {details.get('trailing_space', 0)}件")
        if details.get('has_fullwidth'):
            st.write("- 全角スペース: あり")
        if details.get('has_invisible'):
            st.write(f"- 不可視文字: {details.get('invisible_types', [])}")

    elif issue.issue_type == IssueType.PII_DETECTED:
        st.markdown("**検出されたPII種別:**")
        for pii_type in details.get('pii_types', []):
            pii_labels = {
                "PHONE": "📞 電話番号",
                "EMAIL": "📧 メールアドレス",
                "CREDIT_CARD": "💳 クレジットカード番号",
                "ID_NUMBER": "🆔 ID番号"
            }
            st.write(f"- {pii_labels.get(pii_type, pii_type)}")

    elif issue.issue_type == IssueType.LABEL_TYPO:
        st.markdown("**表記ゆれ候補:**")
        for pair in details.get('similar_pairs', [])[:5]:
            st.write(f"- `{pair['from']}` → `{pair['to']}` ({pair['score']:.0%})")

    elif issue.issue_type == IssueType.NEW_LABEL:
        st.markdown("**新規ラベル:**")
        new_labels = details.get('new_labels', [])
        st.code(", ".join(new_labels[:10]))

    elif issue.issue_type == IssueType.DATE_INCONSISTENT:
        st.markdown("**検出されたフォーマット:**")
        formats = details.get('detected_formats', [])
        for fmt in formats[:5]:
            st.write(f"- `{fmt}`")
        if details.get('recommended_format'):
            st.info(f"推奨フォーマット: `{details['recommended_format']}`")

    elif issue.issue_type == IssueType.TYPE_MISMATCH:
        st.markdown("**不正な値の例:**")
        invalid = details.get('invalid_values', [])
        st.code(", ".join(str(v) for v in invalid[:5]))

    elif issue.issue_type == IssueType.RANGE_VIOLATION:
        st.markdown("**値の範囲:**")
        st.write(f"- 最小値: {details.get('min_value')}")
        st.write(f"- 最大値: {details.get('max_value')}")
        if 'expected_min' in details:
            st.write(f"- 期待範囲: {details.get('expected_min')} 〜 {details.get('expected_max')}")

    elif issue.issue_type == IssueType.HIGH_CARDINALITY:
        st.markdown("**カーディナリティ:**")
        st.write(f"- 基準データ: {details.get('reference_count')}種類")
        st.write(f"- 現在データ: {details.get('current_count')}種類")

    elif issue.issue_type == IssueType.DISTRIBUTION_DRIFT:
        st.markdown("**PSIスコア:**")
        psi_score = details.get('psi_score', 0)
        st.write(f"- PSI: {psi_score:.3f}")

        # PSIの解釈
        if psi_score > 0.25:
            st.error("⚠️ 大幅な分布変化（PSI > 0.25）")
        elif psi_score > 0.1:
            st.warning("⚠️ 中程度の分布変化（PSI > 0.1）")
        else:
            st.info("軽微な分布変化")

        # 分布比較チャート
        ref_dist = details.get('reference_dist', {})
        cur_dist = details.get('current_dist', {})

        if ref_dist and cur_dist:
            st.markdown("**分布比較:**")
            render_distribution_comparison(ref_dist, cur_dist)


# レガシー関数（後方互換性のため）
def apply_single_fix(issue):
    """単一の問題を修正（レガシー関数 - FixExecutorを使用）"""
    from .workspace import apply_and_record

    df = st.session_state.cleansing_df
    recommender = FixRecommender(df)
    recommendations = recommender.recommend(issue)

    # 最初の安全な修正を適用
    safe_recs = [r for r in recommendations if r.risk_level == FixRiskLevel.SAFE]
    if safe_recs:
        rec = safe_recs[0]
        executor = FixExecutor(df)
        new_df = executor.execute(rec)
        st.session_state.cleansing_df = new_df
        apply_and_record(rec.operation, rec.affected_column or "", rec.params)


def apply_safe_fixes(issues):
    """安全な修正を一括適用"""
    from .workspace import apply_and_record

    df = st.session_state.cleansing_df

    for issue in issues:
        recommender = FixRecommender(df)
        recommendations = recommender.recommend(issue)

        # 安全な修正のみ適用
        safe_recs = [r for r in recommendations if r.risk_level == FixRiskLevel.SAFE]
        if safe_recs:
            rec = safe_recs[0]
            executor = FixExecutor(df)
            df = executor.execute(rec)
            apply_and_record(rec.operation, rec.affected_column or "", rec.params)

    st.session_state.cleansing_df = df
