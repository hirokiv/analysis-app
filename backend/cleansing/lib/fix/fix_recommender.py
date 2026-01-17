"""
Fix Recommender - 問題に対する修正提案を生成

検出された問題に対して、適切な修正方法を提案する
"""

from typing import List
import pandas as pd

from ..analysis.issue_analyzer import Issue, IssueType
from .fix_types import FixRecommendation, FixRiskLevel


class FixRecommender:
    """
    問題に対する修正提案を生成するクラス
    """

    def __init__(self, df: pd.DataFrame):
        self.df = df

    def recommend(self, issue: Issue) -> List[FixRecommendation]:
        """問題に対する修正提案を生成"""
        recommenders = {
            IssueType.WHITESPACE: self._recommend_whitespace_fix,
            IssueType.INVISIBLE_CHARS: self._recommend_whitespace_fix,
            IssueType.PII_DETECTED: self._recommend_pii_fix,
            IssueType.LABEL_TYPO: self._recommend_label_typo_fix,
            IssueType.NEW_LABEL: self._recommend_new_label_fix,
            IssueType.DATE_INCONSISTENT: self._recommend_date_fix,
            IssueType.TYPE_MISMATCH: self._recommend_type_fix,
            IssueType.NULL_SPIKE: self._recommend_null_fix,
            IssueType.RANGE_VIOLATION: self._recommend_range_fix,
            IssueType.HIGH_CARDINALITY: self._recommend_cardinality_fix,
            IssueType.DISTRIBUTION_DRIFT: self._recommend_drift_fix,
        }

        recommender = recommenders.get(issue.issue_type)
        if recommender:
            return recommender(issue)
        return []

    def _recommend_whitespace_fix(self, issue: Issue) -> List[FixRecommendation]:
        """空白問題の修正提案"""
        col = issue.column
        recommendations = []

        # 1. 標準トリム
        recommendations.append(FixRecommendation(
            fix_id=f"trim_{col}",
            title="トリム（空白除去）",
            description="先頭・末尾の空白を除去します",
            risk_level=FixRiskLevel.SAFE,
            operation="trim",
            params={"column": col},
            affected_column=col,
            estimated_changes=issue.affected_count,
        ))

        # 2. 全角スペースも含めたトリム
        if issue.details.get("has_fullwidth"):
            recommendations.append(FixRecommendation(
                fix_id=f"trim_fullwidth_{col}",
                title="トリム（全角スペース含む）",
                description="全角スペースも半角に変換してトリムします",
                risk_level=FixRiskLevel.SAFE,
                operation="trim_fullwidth",
                params={"column": col},
                affected_column=col,
                estimated_changes=issue.affected_count,
            ))

        # 3. 不可視文字の除去
        if issue.details.get("has_invisible"):
            recommendations.append(FixRecommendation(
                fix_id=f"remove_invisible_{col}",
                title="不可視文字を除去",
                description="タブ、改行、ゼロ幅スペースなどを除去します",
                risk_level=FixRiskLevel.LOW,
                operation="remove_invisible",
                params={"column": col},
                affected_column=col,
                estimated_changes=issue.affected_count,
            ))

        return recommendations

    def _recommend_pii_fix(self, issue: Issue) -> List[FixRecommendation]:
        """PII問題の修正提案"""
        col = issue.column
        pii_types = issue.details.get("pii_types", [])
        recommendations = []

        # 1. 全PIIをマスク
        recommendations.append(FixRecommendation(
            fix_id=f"mask_all_pii_{col}",
            title="全PIIをマスク",
            description=f"検出されたPII（{', '.join(pii_types)}）をマスクします",
            risk_level=FixRiskLevel.SAFE,
            operation="mask_pii",
            params={"column": col, "pii_types": pii_types},
            affected_column=col,
            estimated_changes=issue.affected_count,
        ))

        # 2. 種別ごとのマスク
        for pii_type in pii_types:
            pii_labels = {
                "PHONE": "電話番号",
                "EMAIL": "メールアドレス",
                "CREDIT_CARD": "クレジットカード番号",
                "ID_NUMBER": "ID番号",
            }
            recommendations.append(FixRecommendation(
                fix_id=f"mask_{pii_type.lower()}_{col}",
                title=f"{pii_labels.get(pii_type, pii_type)}をマスク",
                description=f"{pii_labels.get(pii_type, pii_type)}のみをマスクします",
                risk_level=FixRiskLevel.SAFE,
                operation="mask_pii_type",
                params={"column": col, "pii_type": pii_type},
                affected_column=col,
            ))

        # 3. 列を削除（高リスク）
        recommendations.append(FixRecommendation(
            fix_id=f"drop_pii_column_{col}",
            title="列を削除",
            description="PII を含む列全体を削除します",
            risk_level=FixRiskLevel.HIGH,
            operation="drop_column",
            params={"column": col},
            requires_confirmation=True,
            confirmation_message=f"列 '{col}' を完全に削除してもよろしいですか？この操作は元に戻せません。",
            affected_column=col,
        ))

        return recommendations

    def _recommend_label_typo_fix(self, issue: Issue) -> List[FixRecommendation]:
        """表記ゆれの修正提案"""
        col = issue.column
        similar_pairs = issue.details.get("similar_pairs", [])
        recommendations = []

        if not similar_pairs:
            return recommendations

        # マッピングを生成
        mappings = {pair["from"]: pair["to"] for pair in similar_pairs}

        # 1. 全てのマッピングを適用
        recommendations.append(FixRecommendation(
            fix_id=f"apply_all_mappings_{col}",
            title="全ての表記ゆれを修正",
            description=f"{len(mappings)}件のマッピングを適用します",
            risk_level=FixRiskLevel.LOW,
            operation="apply_mapping",
            params={"column": col, "mappings": mappings},
            requires_confirmation=True,
            confirmation_message="以下のマッピングを適用します:\n" + "\n".join(
                f"  {k} → {v}" for k, v in list(mappings.items())[:10]
            ),
            affected_column=col,
            estimated_changes=len(similar_pairs),
        ))

        # 2. 個別のマッピング（類似度が高いものから）
        for pair in sorted(similar_pairs, key=lambda x: x["score"], reverse=True)[:5]:
            from_val = pair["from"]
            to_val = pair["to"]
            score = pair["score"]

            recommendations.append(FixRecommendation(
                fix_id=f"map_{col}_{from_val[:10]}",
                title=f"'{from_val}' → '{to_val}'",
                description=f"類似度 {score:.0%} のマッピング",
                risk_level=FixRiskLevel.SAFE,
                operation="apply_mapping",
                params={"column": col, "mappings": {from_val: to_val}},
                affected_column=col,
            ))

        return recommendations

    def _recommend_new_label_fix(self, issue: Issue) -> List[FixRecommendation]:
        """新規ラベルの修正提案"""
        col = issue.column
        new_labels = issue.details.get("new_labels", [])
        recommendations = []

        if not new_labels:
            return recommendations

        # 1. 「その他」にまとめる
        other_mapping = {label: "その他" for label in new_labels}
        recommendations.append(FixRecommendation(
            fix_id=f"group_new_labels_{col}",
            title="新規ラベルを「その他」に統合",
            description=f"{len(new_labels)}件の新規ラベルを「その他」にまとめます",
            risk_level=FixRiskLevel.MEDIUM,
            operation="apply_mapping",
            params={"column": col, "mappings": other_mapping},
            requires_confirmation=True,
            confirmation_message=f"以下のラベルを「その他」に統合します:\n{', '.join(new_labels[:10])}",
            affected_column=col,
            estimated_changes=len(new_labels),
        ))

        # 2. NULLに置換
        null_mapping = {label: None for label in new_labels}
        recommendations.append(FixRecommendation(
            fix_id=f"nullify_new_labels_{col}",
            title="新規ラベルをNULLに",
            description=f"新規ラベルをNULL（欠損値）にします",
            risk_level=FixRiskLevel.MEDIUM,
            operation="apply_mapping",
            params={"column": col, "mappings": null_mapping},
            requires_confirmation=True,
            confirmation_message=f"以下のラベルをNULLに変換します:\n{', '.join(new_labels[:10])}",
            affected_column=col,
        ))

        # 3. 該当行を削除
        recommendations.append(FixRecommendation(
            fix_id=f"drop_new_label_rows_{col}",
            title="新規ラベルの行を削除",
            description="新規ラベルを含む行を削除します",
            risk_level=FixRiskLevel.HIGH,
            operation="filter_values",
            params={"column": col, "exclude_values": new_labels},
            requires_confirmation=True,
            confirmation_message=f"新規ラベルを含む行を削除します。データが減少します。",
            affected_column=col,
        ))

        return recommendations

    def _recommend_date_fix(self, issue: Issue) -> List[FixRecommendation]:
        """日付フォーマット不整合の修正提案"""
        col = issue.column
        detected_formats = issue.details.get("detected_formats", [])
        format_counts = issue.details.get("format_counts", {})
        recommendations = []

        # 検出されたフォーマットの説明を生成
        format_summary = ""
        if detected_formats:
            format_details = []
            for fmt in detected_formats[:3]:
                count = format_counts.get(fmt, 0)
                format_details.append(f"{fmt}: {count}件")
            format_summary = f"検出: {', '.join(format_details)}"

        # 推奨フォーマット定義
        target_formats = [
            {
                "id": "iso",
                "format": "%Y-%m-%d",
                "title": "ISO形式 (YYYY-MM-DD)",
                "example": "2024-01-15",
                "description": "国際標準、ソート可能",
                "recommended": True,
            },
            {
                "id": "slash_ymd",
                "format": "%Y/%m/%d",
                "title": "日本形式 (YYYY/MM/DD)",
                "example": "2024/01/15",
                "description": "日本で広く使用",
                "recommended": False,
            },
            {
                "id": "compact",
                "format": "%Y%m%d",
                "title": "コンパクト形式 (YYYYMMDD)",
                "example": "20240115",
                "description": "ファイル名やID向け",
                "recommended": False,
            },
            {
                "id": "slash_dmy",
                "format": "%d/%m/%Y",
                "title": "欧州形式 (DD/MM/YYYY)",
                "example": "15/01/2024",
                "description": "欧州で使用",
                "recommended": False,
            },
            {
                "id": "text_mdy",
                "format": "%b %d, %Y",
                "title": "英語形式 (Jan 15, 2024)",
                "example": "Jan 15, 2024",
                "description": "英語圏で使用",
                "recommended": False,
            },
        ]

        # 各フォーマットへの変換オプション
        for fmt_info in target_formats:
            rec_label = " (推奨)" if fmt_info["recommended"] else ""
            recommendations.append(FixRecommendation(
                fix_id=f"standardize_date_{fmt_info['id']}_{col}",
                title=f"{fmt_info['title']}{rec_label}",
                description=f"{fmt_info['description']}。例: {fmt_info['example']}。{format_summary}",
                risk_level=FixRiskLevel.LOW,
                operation="standardize_date",
                params={"column": col, "target_format": fmt_info["format"]},
                affected_column=col,
                estimated_changes=issue.affected_count,
            ))

        # datetime型に変換
        recommendations.append(FixRecommendation(
            fix_id=f"convert_to_datetime_{col}",
            title="datetime型に変換",
            description="文字列からPandas datetime型に変換します（内部処理向け）",
            risk_level=FixRiskLevel.LOW,
            operation="convert_to_datetime",
            params={"column": col},
            affected_column=col,
        ))

        # パースできない値をNULLに
        parse_errors = issue.details.get("parse_error_count", 0)
        if parse_errors > 0:
            recommendations.append(FixRecommendation(
                fix_id=f"nullify_invalid_dates_{col}",
                title="無効な日付をNULLに",
                description=f"パースできない日付 ({parse_errors}件) をNULLにします",
                risk_level=FixRiskLevel.MEDIUM,
                operation="nullify_invalid_dates",
                params={"column": col},
                requires_confirmation=True,
                confirmation_message=f"約{parse_errors}件の無効な日付がNULLになります",
                affected_column=col,
            ))

        return recommendations

    def _recommend_type_fix(self, issue: Issue) -> List[FixRecommendation]:
        """型混在の修正提案"""
        col = issue.column
        invalid_values = issue.details.get("invalid_values", [])
        recommendations = []

        # 1. 数値に変換（エラーはNULL）
        recommendations.append(FixRecommendation(
            fix_id=f"convert_to_numeric_{col}",
            title="数値型に変換",
            description="数値に変換できない値はNULLになります",
            risk_level=FixRiskLevel.MEDIUM,
            operation="convert_to_numeric",
            params={"column": col, "errors": "coerce"},
            requires_confirmation=True,
            confirmation_message=f"非数値（{', '.join(str(v) for v in invalid_values[:5])}など）はNULLになります",
            affected_column=col,
            estimated_changes=issue.affected_count,
        ))

        # 2. 不正値を特定の値に置換
        recommendations.append(FixRecommendation(
            fix_id=f"replace_invalid_numeric_{col}",
            title="不正値を0に置換",
            description="数値に変換できない値を0に置換します",
            risk_level=FixRiskLevel.MEDIUM,
            operation="replace_invalid_numeric",
            params={"column": col, "replacement": 0},
            requires_confirmation=True,
            confirmation_message="数値に変換できない値が0になります",
            affected_column=col,
        ))

        # 3. 不正値の行を削除
        recommendations.append(FixRecommendation(
            fix_id=f"drop_invalid_rows_{col}",
            title="不正値の行を削除",
            description="数値に変換できない行を削除します",
            risk_level=FixRiskLevel.HIGH,
            operation="filter_numeric",
            params={"column": col},
            requires_confirmation=True,
            confirmation_message=f"約{issue.affected_count}行が削除される可能性があります",
            affected_column=col,
        ))

        return recommendations

    def _recommend_null_fix(self, issue: Issue) -> List[FixRecommendation]:
        """NULL急増の修正提案"""
        col = issue.column
        null_count = issue.details.get("null_count", issue.affected_count)
        recommendations = []

        # 列の型を確認
        if col in self.df.columns:
            is_numeric = pd.api.types.is_numeric_dtype(self.df[col])
        else:
            is_numeric = False

        if is_numeric:
            # 数値列の場合
            # 1. 平均値で補完
            recommendations.append(FixRecommendation(
                fix_id=f"fill_mean_{col}",
                title="平均値で補完",
                description="欠損値を列の平均値で補完します",
                risk_level=FixRiskLevel.MEDIUM,
                operation="fill_na",
                params={"column": col, "method": "mean"},
                requires_confirmation=True,
                confirmation_message=f"{null_count}件の欠損値が平均値で補完されます",
                affected_column=col,
                estimated_changes=null_count,
            ))

            # 2. 中央値で補完
            recommendations.append(FixRecommendation(
                fix_id=f"fill_median_{col}",
                title="中央値で補完",
                description="欠損値を列の中央値で補完します",
                risk_level=FixRiskLevel.MEDIUM,
                operation="fill_na",
                params={"column": col, "method": "median"},
                requires_confirmation=True,
                confirmation_message=f"{null_count}件の欠損値が中央値で補完されます",
                affected_column=col,
            ))

            # 3. 0で補完
            recommendations.append(FixRecommendation(
                fix_id=f"fill_zero_{col}",
                title="0で補完",
                description="欠損値を0で補完します",
                risk_level=FixRiskLevel.LOW,
                operation="fill_na",
                params={"column": col, "value": 0},
                affected_column=col,
            ))
        else:
            # 文字列列の場合
            # 1. 最頻値で補完
            recommendations.append(FixRecommendation(
                fix_id=f"fill_mode_{col}",
                title="最頻値で補完",
                description="欠損値を最も頻度の高い値で補完します",
                risk_level=FixRiskLevel.MEDIUM,
                operation="fill_na",
                params={"column": col, "method": "mode"},
                requires_confirmation=True,
                confirmation_message=f"{null_count}件の欠損値が最頻値で補完されます",
                affected_column=col,
            ))

            # 2. 「不明」で補完
            recommendations.append(FixRecommendation(
                fix_id=f"fill_unknown_{col}",
                title="「不明」で補完",
                description="欠損値を「不明」で補完します",
                risk_level=FixRiskLevel.LOW,
                operation="fill_na",
                params={"column": col, "value": "不明"},
                affected_column=col,
            ))

        # 4. 欠損行を削除
        recommendations.append(FixRecommendation(
            fix_id=f"drop_na_rows_{col}",
            title="欠損行を削除",
            description="この列に欠損値がある行を削除します",
            risk_level=FixRiskLevel.HIGH,
            operation="drop_na",
            params={"column": col},
            requires_confirmation=True,
            confirmation_message=f"約{null_count}行が削除されます",
            affected_column=col,
        ))

        # 5. 列を削除
        recommendations.append(FixRecommendation(
            fix_id=f"drop_column_{col}",
            title="列を削除",
            description="欠損率が高いため列全体を削除します",
            risk_level=FixRiskLevel.HIGH,
            operation="drop_column",
            params={"column": col},
            requires_confirmation=True,
            confirmation_message=f"列 '{col}' を完全に削除します",
            affected_column=col,
        ))

        return recommendations

    def _recommend_range_fix(self, issue: Issue) -> List[FixRecommendation]:
        """範囲違反の修正提案"""
        col = issue.column
        expected_min = issue.details.get("expected_min")
        expected_max = issue.details.get("expected_max")
        recommendations = []

        # 1. 範囲外の値をクリップ
        if expected_min is not None and expected_max is not None:
            recommendations.append(FixRecommendation(
                fix_id=f"clip_range_{col}",
                title=f"範囲内にクリップ ({expected_min}〜{expected_max})",
                description="範囲外の値を最小値/最大値に丸めます",
                risk_level=FixRiskLevel.MEDIUM,
                operation="clip",
                params={"column": col, "min": expected_min, "max": expected_max},
                requires_confirmation=True,
                confirmation_message=f"範囲外の値が {expected_min}〜{expected_max} に丸められます",
                affected_column=col,
                estimated_changes=issue.affected_count,
            ))

        # 2. 範囲外の値をNULLに
        recommendations.append(FixRecommendation(
            fix_id=f"nullify_outliers_{col}",
            title="範囲外の値をNULLに",
            description="範囲外の値をNULL（欠損値）にします",
            risk_level=FixRiskLevel.MEDIUM,
            operation="nullify_outliers",
            params={"column": col, "min": expected_min, "max": expected_max},
            requires_confirmation=True,
            confirmation_message=f"約{issue.affected_count}件の値がNULLになります",
            affected_column=col,
        ))

        # 3. 範囲外の行を削除
        recommendations.append(FixRecommendation(
            fix_id=f"filter_range_{col}",
            title="範囲外の行を削除",
            description="範囲外の値を含む行を削除します",
            risk_level=FixRiskLevel.HIGH,
            operation="filter_range",
            params={"column": col, "min": expected_min, "max": expected_max},
            requires_confirmation=True,
            confirmation_message=f"約{issue.affected_count}行が削除されます",
            affected_column=col,
        ))

        return recommendations

    def _recommend_cardinality_fix(self, issue: Issue) -> List[FixRecommendation]:
        """カーディナリティ爆発の修正提案"""
        col = issue.column
        current_count = issue.details.get("current_count", 0)
        reference_count = issue.details.get("reference_count", 0)
        recommendations = []

        # 1. 出現頻度の低い値を「その他」にまとめる
        recommendations.append(FixRecommendation(
            fix_id=f"group_rare_{col}",
            title="レアな値を「その他」に統合",
            description="出現頻度1%未満の値を「その他」にまとめます",
            risk_level=FixRiskLevel.MEDIUM,
            operation="group_rare_values",
            params={"column": col, "threshold": 0.01, "other_label": "その他"},
            requires_confirmation=True,
            confirmation_message="出現頻度の低い値が「その他」に統合されます",
            affected_column=col,
        ))

        # 2. 上位N件のみ残す
        top_n = min(reference_count * 2, 50) if reference_count > 0 else 20
        recommendations.append(FixRecommendation(
            fix_id=f"keep_top_n_{col}",
            title=f"上位{top_n}件のみ保持",
            description=f"出現頻度の高い上位{top_n}件以外を「その他」にまとめます",
            risk_level=FixRiskLevel.MEDIUM,
            operation="keep_top_n",
            params={"column": col, "n": top_n, "other_label": "その他"},
            requires_confirmation=True,
            confirmation_message=f"上位{top_n}件以外の値が「その他」になります",
            affected_column=col,
        ))

        # 3. 列を削除
        recommendations.append(FixRecommendation(
            fix_id=f"drop_high_card_column_{col}",
            title="列を削除",
            description="カーディナリティが高すぎるため列を削除します",
            risk_level=FixRiskLevel.HIGH,
            operation="drop_column",
            params={"column": col},
            requires_confirmation=True,
            confirmation_message=f"列 '{col}' を完全に削除します",
            affected_column=col,
        ))

        return recommendations

    def _recommend_drift_fix(self, issue: Issue) -> List[FixRecommendation]:
        """分布ドリフトの修正提案"""
        # 分布ドリフトは自動修正が難しいため、情報提供のみ
        return [
            FixRecommendation(
                fix_id=f"drift_info_{issue.column}",
                title="分布変化の確認",
                description="分布変化はデータの特性変化を示します。原因調査を推奨します。",
                risk_level=FixRiskLevel.MEDIUM,
                operation="none",
                params={},
                can_preview=False,
                requires_confirmation=False,
                affected_column=issue.column,
            )
        ]
