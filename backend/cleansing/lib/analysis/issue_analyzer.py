"""
Issue Analyzer - データ品質問題の統合検出

全8ケースの問題を自動検出し、修正提案を生成する
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Dict, Any, Optional
import pandas as pd


class IssueSeverity(Enum):
    """問題の深刻度"""
    CRITICAL = "critical"  # 即時対応必要
    WARNING = "warning"    # 確認推奨
    INFO = "info"          # 参考情報


class IssueType(Enum):
    """問題の種別（8ケースに対応）"""
    # Case 1: Label Chaos
    LABEL_TYPO = "label_typo"
    NEW_LABEL = "new_label"

    # Case 2: Silent Drift
    DISTRIBUTION_DRIFT = "distribution_drift"

    # Case 3: Cardinality Explosion
    HIGH_CARDINALITY = "high_cardinality"

    # Case 4: Type/Null Corruption
    TYPE_MISMATCH = "type_mismatch"
    NULL_SPIKE = "null_spike"

    # Case 5: Logic Error
    RANGE_VIOLATION = "range_violation"
    DATE_ORDER_ERROR = "date_order_error"
    LOGIC_ERROR = "logic_error"

    # Case 6: Whitespace Issues
    WHITESPACE = "whitespace"
    INVISIBLE_CHARS = "invisible_chars"

    # Case 7: PII Leakage
    PII_DETECTED = "pii_detected"

    # Case 8: Date Format Inconsistency
    DATE_INCONSISTENT = "date_inconsistent"


@dataclass
class Issue:
    """検出された問題"""
    issue_type: IssueType
    severity: IssueSeverity
    column: str
    title: str
    description: str
    affected_count: int = 0
    affected_rate: float = 0.0
    details: Dict[str, Any] = field(default_factory=dict)

    # Quick Fix 関連
    can_auto_fix: bool = False
    fix_operation: Optional[str] = None
    fix_params: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "issue_type": self.issue_type.value,
            "severity": self.severity.value,
            "column": self.column,
            "title": self.title,
            "description": self.description,
            "affected_count": self.affected_count,
            "affected_rate": self.affected_rate,
            "details": self.details,
            "can_auto_fix": self.can_auto_fix,
            "fix_operation": self.fix_operation,
            "fix_params": self.fix_params,
        }


@dataclass
class ScanResult:
    """スキャン結果"""
    total_issues: int = 0
    critical_count: int = 0
    warning_count: int = 0
    info_count: int = 0
    issues: List[Issue] = field(default_factory=list)
    scanned_columns: List[str] = field(default_factory=list)
    scan_time_ms: float = 0.0

    def add_issue(self, issue: Issue):
        self.issues.append(issue)
        self.total_issues += 1
        if issue.severity == IssueSeverity.CRITICAL:
            self.critical_count += 1
        elif issue.severity == IssueSeverity.WARNING:
            self.warning_count += 1
        else:
            self.info_count += 1

    def get_issues_by_severity(self, severity: IssueSeverity) -> List[Issue]:
        return [i for i in self.issues if i.severity == severity]

    def get_issues_by_type(self, issue_type: IssueType) -> List[Issue]:
        return [i for i in self.issues if i.issue_type == issue_type]

    def get_issues_by_column(self, column: str) -> List[Issue]:
        return [i for i in self.issues if i.column == column]

    def get_auto_fixable_issues(self) -> List[Issue]:
        return [i for i in self.issues if i.can_auto_fix]


class IssueAnalyzer:
    """
    データ品質問題の統合アナライザー

    既存の SchemaDetector, QualityDetector を統合し、
    全ての問題を一括で検出する
    """

    def __init__(
        self,
        df: pd.DataFrame,
        df_reference: Optional[pd.DataFrame] = None
    ):
        self.df = df
        self.df_reference = df_reference
        self.result = ScanResult()

    def scan_all(self, columns: Optional[List[str]] = None) -> ScanResult:
        """全ての問題をスキャン"""
        import time
        start_time = time.time()

        if columns is None:
            columns = list(self.df.columns)

        self.result = ScanResult(scanned_columns=columns)

        # Case 6: Whitespace (全文字列列)
        self._scan_whitespace(columns)

        # Case 7: PII (全文字列列)
        self._scan_pii(columns)

        # Case 8: Date Format (日付らしい列)
        self._scan_date_format(columns)

        # Case 4: Type/Null (全列)
        self._scan_type_null(columns)

        # Case 5: Logic Error (数値列、日付列)
        self._scan_logic_errors(columns)

        # 基準データがある場合のみ
        if self.df_reference is not None:
            # Case 1: Label Chaos
            self._scan_label_chaos(columns)

            # Case 2: Distribution Drift
            self._scan_distribution_drift(columns)

            # Case 3: Cardinality Explosion
            self._scan_cardinality(columns)

        self.result.scan_time_ms = (time.time() - start_time) * 1000
        return self.result

    def _get_string_columns(self, columns: List[str]) -> List[str]:
        """文字列型の列を取得"""
        return [c for c in columns if c in self.df.columns and self.df[c].dtype == 'object']

    def _get_numeric_columns(self, columns: List[str]) -> List[str]:
        """数値型の列を取得"""
        return [c for c in columns if c in self.df.columns and pd.api.types.is_numeric_dtype(self.df[c])]

    def _scan_whitespace(self, columns: List[str]):
        """Case 6: 空白問題のスキャン"""
        from .quality import QualityDetector

        detector = QualityDetector()
        string_cols = self._get_string_columns(columns)

        for col in string_cols:
            try:
                report = detector.check_whitespace(self.df, col)

                if report.has_whitespace_issues:
                    total_issues = (
                        report.leading_space_count +
                        report.trailing_space_count +
                        (report.fullwidth_space_count if hasattr(report, 'fullwidth_space_count') else 0)
                    )

                    details = {
                        "leading_space": report.leading_space_count,
                        "trailing_space": report.trailing_space_count,
                        "has_fullwidth": report.has_fullwidth_space,
                        "has_invisible": report.has_invisible_chars,
                    }

                    if hasattr(report, 'invisible_char_types'):
                        details["invisible_types"] = report.invisible_char_types

                    issue = Issue(
                        issue_type=IssueType.WHITESPACE,
                        severity=IssueSeverity.WARNING,
                        column=col,
                        title="空白・不可視文字",
                        description=f"先頭/末尾の空白や不可視文字が検出されました",
                        affected_count=total_issues,
                        affected_rate=total_issues / len(self.df) if len(self.df) > 0 else 0,
                        details=details,
                        can_auto_fix=True,
                        fix_operation="trim",
                        fix_params={"column": col, "remove_fullwidth": True}
                    )
                    self.result.add_issue(issue)
            except Exception:
                pass

    def _scan_pii(self, columns: List[str]):
        """Case 7: PII検出のスキャン"""
        from .quality import QualityDetector

        detector = QualityDetector()
        string_cols = self._get_string_columns(columns)

        for col in string_cols:
            try:
                report = detector.check_pii(self.df, col)

                if report.pii_detected:
                    pii_types_str = ", ".join(report.pii_types)

                    issue = Issue(
                        issue_type=IssueType.PII_DETECTED,
                        severity=IssueSeverity.CRITICAL,
                        column=col,
                        title="個人情報検出",
                        description=f"PII検出: {pii_types_str}",
                        affected_count=report.pii_count,
                        affected_rate=report.pii_count / len(self.df) if len(self.df) > 0 else 0,
                        details={
                            "pii_types": report.pii_types,
                            "samples": report.samples[:5] if hasattr(report, 'samples') else []
                        },
                        can_auto_fix=True,
                        fix_operation="mask_pii",
                        fix_params={"column": col, "pii_types": report.pii_types}
                    )
                    self.result.add_issue(issue)
            except Exception:
                pass

    def _scan_date_format(self, columns: List[str]):
        """Case 8: 日付フォーマット不整合のスキャン"""
        from .quality import QualityDetector

        detector = QualityDetector()
        string_cols = self._get_string_columns(columns)

        # 日付らしい列名をフィルタ
        date_keywords = ['date', 'time', '日付', '日時', 'created', 'updated', 'timestamp']
        date_cols = [c for c in string_cols if any(kw in c.lower() for kw in date_keywords)]

        for col in date_cols:
            try:
                report = detector.check_date_format(self.df, col)

                if report.is_inconsistent and report.format_count >= 2:
                    issue = Issue(
                        issue_type=IssueType.DATE_INCONSISTENT,
                        severity=IssueSeverity.WARNING,
                        column=col,
                        title="日付フォーマット不整合",
                        description=f"{report.format_count}種類のフォーマットが混在",
                        affected_count=report.parse_error_count,
                        affected_rate=report.parse_error_rate,
                        details={
                            "format_count": report.format_count,
                            "detected_formats": report.detected_formats[:5] if hasattr(report, 'detected_formats') else [],
                            "recommended_format": report.recommended_format,
                        },
                        can_auto_fix=True,
                        fix_operation="standardize_date",
                        fix_params={
                            "column": col,
                            "target_format": report.recommended_format or "%Y-%m-%d"
                        }
                    )
                    self.result.add_issue(issue)
            except Exception:
                pass

    def _scan_type_null(self, columns: List[str]):
        """Case 4: 型・NULL異常のスキャン"""
        for col in columns:
            if col not in self.df.columns:
                continue

            series = self.df[col]

            # NULL率チェック
            null_count = series.isna().sum()
            null_rate = null_count / len(series) if len(series) > 0 else 0

            if null_rate > 0.3:  # 30%以上のNULL
                issue = Issue(
                    issue_type=IssueType.NULL_SPIKE,
                    severity=IssueSeverity.WARNING if null_rate < 0.5 else IssueSeverity.CRITICAL,
                    column=col,
                    title="高NULL率",
                    description=f"欠損値が {null_rate:.1%} あります",
                    affected_count=null_count,
                    affected_rate=null_rate,
                    details={"null_count": null_count},
                    can_auto_fix=False,  # 自動修正は危険
                    fix_operation="fill_na",
                    fix_params={"column": col}
                )
                self.result.add_issue(issue)

            # 数値列の型混入チェック
            if series.dtype == 'object':
                # 数値に変換を試みる
                numeric_converted = pd.to_numeric(series, errors='coerce')
                convertible_count = numeric_converted.notna().sum()

                # 80%以上が数値なのにobject型の場合
                if convertible_count / len(series) > 0.8 and convertible_count < len(series):
                    non_numeric_count = len(series) - convertible_count - null_count

                    if non_numeric_count > 0:
                        # 非数値の値を取得
                        non_numeric_mask = numeric_converted.isna() & series.notna()
                        invalid_values = series[non_numeric_mask].unique()[:10].tolist()

                        issue = Issue(
                            issue_type=IssueType.TYPE_MISMATCH,
                            severity=IssueSeverity.WARNING,
                            column=col,
                            title="型混在",
                            description=f"数値列に文字列が混入: {invalid_values[:3]}",
                            affected_count=non_numeric_count,
                            affected_rate=non_numeric_count / len(series),
                            details={"invalid_values": invalid_values},
                            can_auto_fix=False,  # 確認が必要
                            fix_operation="convert_type",
                            fix_params={"column": col, "target_type": "numeric"}
                        )
                        self.result.add_issue(issue)

    def _scan_logic_errors(self, columns: List[str]):
        """Case 5: ロジックエラーのスキャン"""
        numeric_cols = self._get_numeric_columns(columns)

        for col in numeric_cols:
            series = self.df[col].dropna()
            if len(series) == 0:
                continue

            # 一般的な範囲チェック
            col_lower = col.lower()

            # 年齢列
            if 'age' in col_lower or '年齢' in col_lower:
                invalid_mask = (series < 0) | (series > 150)
                invalid_count = invalid_mask.sum()

                if invalid_count > 0:
                    issue = Issue(
                        issue_type=IssueType.RANGE_VIOLATION,
                        severity=IssueSeverity.WARNING,
                        column=col,
                        title="範囲外の値",
                        description=f"年齢として不正な値 (0-150の範囲外)",
                        affected_count=invalid_count,
                        affected_rate=invalid_count / len(self.df),
                        details={
                            "min_value": float(series.min()),
                            "max_value": float(series.max()),
                            "expected_min": 0,
                            "expected_max": 150,
                        },
                        can_auto_fix=False,
                        fix_operation="filter_range",
                        fix_params={"column": col, "min": 0, "max": 150}
                    )
                    self.result.add_issue(issue)

            # 価格・金額列
            elif any(kw in col_lower for kw in ['price', 'amount', '価格', '金額', 'cost']):
                negative_count = (series < 0).sum()

                if negative_count > 0:
                    issue = Issue(
                        issue_type=IssueType.RANGE_VIOLATION,
                        severity=IssueSeverity.WARNING,
                        column=col,
                        title="負の値",
                        description=f"価格/金額に負の値が存在",
                        affected_count=negative_count,
                        affected_rate=negative_count / len(self.df),
                        details={"min_value": float(series.min())},
                        can_auto_fix=False,
                        fix_operation="filter_range",
                        fix_params={"column": col, "min": 0}
                    )
                    self.result.add_issue(issue)

    def _scan_label_chaos(self, columns: List[str]):
        """Case 1: ラベル混乱のスキャン"""
        from .schema import SchemaDetector

        detector = SchemaDetector()

        # カテゴリカル列を取得
        categorical_cols = [
            c for c in columns
            if c in self.df.columns
            and c in self.df_reference.columns
            and (self.df[c].dtype == 'object' or self.df[c].nunique() < 20)
        ]

        for col in categorical_cols:
            try:
                report = detector.check_labels(self.df_reference, self.df, col)

                # 新規ラベル
                if report.new_labels:
                    issue = Issue(
                        issue_type=IssueType.NEW_LABEL,
                        severity=IssueSeverity.WARNING,
                        column=col,
                        title="新規ラベル",
                        description=f"{len(report.new_labels)}件の未知のラベル",
                        affected_count=len(report.new_labels),
                        details={"new_labels": list(report.new_labels)[:10]},
                        can_auto_fix=False,
                        fix_operation="apply_mapping",
                        fix_params={"column": col}
                    )
                    self.result.add_issue(issue)

                # 表記ゆれ
                if report.similar_pairs:
                    mappings = {pair[0]: pair[1] for pair in report.similar_pairs}

                    issue = Issue(
                        issue_type=IssueType.LABEL_TYPO,
                        severity=IssueSeverity.WARNING,
                        column=col,
                        title="表記ゆれ",
                        description=f"{len(report.similar_pairs)}件の類似ラベル",
                        affected_count=len(report.similar_pairs),
                        details={
                            "similar_pairs": [
                                {"from": p[0], "to": p[1], "score": p[2]}
                                for p in report.similar_pairs[:10]
                            ]
                        },
                        can_auto_fix=True,
                        fix_operation="apply_mapping",
                        fix_params={"column": col, "mappings": mappings}
                    )
                    self.result.add_issue(issue)
            except Exception:
                pass

    def _scan_distribution_drift(self, columns: List[str]):
        """Case 2: 分布ドリフトのスキャン"""
        from .drift import DriftDetector

        categorical_cols = [
            c for c in columns
            if c in self.df.columns
            and c in self.df_reference.columns
            and (self.df[c].dtype == 'object' or self.df[c].nunique() < 20)
        ]

        try:
            detector = DriftDetector(self.df_reference, self.df)

            for col in categorical_cols:
                try:
                    col_report = detector.detect_column(col)

                    if col_report.psi_score and col_report.psi_score > 0.1:
                        severity = IssueSeverity.CRITICAL if col_report.psi_score > 0.25 else IssueSeverity.WARNING

                        issue = Issue(
                            issue_type=IssueType.DISTRIBUTION_DRIFT,
                            severity=severity,
                            column=col,
                            title="分布変化",
                            description=f"PSI = {col_report.psi_score:.3f}",
                            affected_count=0,
                            affected_rate=0,
                            details={
                                "psi_score": col_report.psi_score,
                                "reference_dist": col_report.reference_dist,
                                "current_dist": col_report.current_dist,
                            },
                            can_auto_fix=False,  # 分布変化は自動修正不可
                        )
                        self.result.add_issue(issue)
                except Exception:
                    pass
        except Exception:
            pass

    def _scan_cardinality(self, columns: List[str]):
        """Case 3: カーディナリティ爆発のスキャン"""
        from .schema import SchemaDetector

        detector = SchemaDetector()

        categorical_cols = [
            c for c in columns
            if c in self.df.columns
            and c in self.df_reference.columns
            and self.df_reference[c].dtype == 'object'
        ]

        for col in categorical_cols:
            try:
                report = detector.check_cardinality(
                    self.df_reference, self.df, col, threshold=50
                )

                if report.is_high_cardinality:
                    issue = Issue(
                        issue_type=IssueType.HIGH_CARDINALITY,
                        severity=IssueSeverity.WARNING,
                        column=col,
                        title="カーディナリティ爆発",
                        description=f"ユニーク値が {report.reference_unique_count} → {report.current_unique_count} に増加",
                        affected_count=report.current_unique_count - report.reference_unique_count,
                        details={
                            "reference_count": report.reference_unique_count,
                            "current_count": report.current_unique_count,
                            "recommendation": report.recommendation,
                        },
                        can_auto_fix=False,
                        fix_operation="group_rare_values",
                        fix_params={"column": col}
                    )
                    self.result.add_issue(issue)
            except Exception:
                pass
