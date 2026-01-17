"""
QualityDetector - データ品質・セキュリティ検出

Cases:
- Case 5: Logic Error (ビジネスルール違反)
- Case 6: Whitespace Issues (不可視文字・空白)
- Case 7: PII Leakage (個人情報混入)
- Case 8: Date Format Inconsistency (日付フォーマット混在)
"""

from dataclasses import dataclass, field
from typing import List, Dict, Set, Optional, Any
import pandas as pd
import numpy as np
import re
from datetime import datetime


@dataclass
class RangeCheckReport:
    """範囲チェックレポート"""
    column: str
    has_violations: bool = False
    violation_count: int = 0
    invalid_values: List[Any] = field(default_factory=list)
    min_value: Optional[float] = None
    max_value: Optional[float] = None


@dataclass
class DateOrderReport:
    """日付順序チェックレポート"""
    start_column: str
    end_column: str
    has_violations: bool = False
    violation_count: int = 0
    violation_indices: List[int] = field(default_factory=list)


@dataclass
class CustomRuleReport:
    """カスタムルールチェックレポート"""
    rule: str
    description: str
    has_violations: bool = False
    violation_count: int = 0
    violation_indices: List[int] = field(default_factory=list)


@dataclass
class WhitespaceReport:
    """空白チェックレポート"""
    column: str
    has_whitespace_issues: bool = False
    leading_space_count: int = 0
    trailing_space_count: int = 0
    has_invisible_chars: bool = False
    invisible_char_types: List[str] = field(default_factory=list)
    has_fullwidth_space: bool = False
    trim_recommended: bool = False
    affected_row_count: int = 0


@dataclass
class PIIReport:
    """PII検出レポート"""
    column: str
    pii_detected: bool = False
    pii_count: int = 0
    pii_types: Set[str] = field(default_factory=set)
    pii_samples: List[Dict[str, Any]] = field(default_factory=list)
    detailed_address_count: int = 0


@dataclass
class DateFormatReport:
    """日付フォーマットチェックレポート"""
    column: str
    is_inconsistent: bool = False
    format_count: int = 0
    detected_formats: List[str] = field(default_factory=list)
    format_counts: Dict[str, int] = field(default_factory=dict)  # 各フォーマットの出現数
    parse_error_count: int = 0
    parse_error_rate: float = 0.0
    recommended_format: Optional[str] = None
    sample_values: Dict[str, List[str]] = field(default_factory=dict)


class QualityDetector:
    """データ品質検出エンジン"""

    # PII検出パターン（厳密版 - 日付との誤検出を防ぐ）
    PII_PATTERNS = {
        # 電話番号（統合パターン）:
        # - 携帯: 090/080/070で始まる（ハイフンあり/なし）
        # - 固定: 0X-XXXX-XXXX形式（03, 06など短い市外局番も対応、ハイフン必須）
        "PHONE": r"0[789]0-\d{4}-\d{4}|0[789]0\d{8}|0[1-6]\d{0,3}-\d{1,4}-\d{4}",
        "EMAIL": r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
        # クレジットカード: 16桁（区切り必須）
        "CREDIT_CARD": r"\d{4}[-\s]\d{4}[-\s]\d{4}[-\s]\d{4}",
        # マイナンバー: 12桁連続（前後に数字がない）
        "ID_NUMBER": r"(?<!\d)\d{12}(?!\d)",
    }

    # 日付として認識されるパターン（PII誤検出防止用）
    DATE_EXCLUSION_PATTERNS = [
        r"\d{4}[-/]\d{2}[-/]\d{2}",      # YYYY-MM-DD, YYYY/MM/DD
        r"\d{2}[-/]\d{2}[-/]\d{4}",      # DD-MM-YYYY, DD/MM/YYYY
        r"\d{8}",                         # YYYYMMDD (8桁連続)
        r"\d{1,2}[-/][A-Za-z]{3}[-/]\d{4}",  # 15-Jan-2024, 15/Jan/2024
        r"[A-Za-z]{3}\s+\d{1,2},?\s*\d{4}",  # Jan 15, 2024
        r"\d{4}年\d{1,2}月\d{1,2}日",     # 日本語日付
    ]

    # 日付フォーマットパターン (pattern, format_name, strptime_format)
    DATE_PATTERNS = [
        # ISO形式 (推奨)
        (r"^\d{4}-\d{2}-\d{2}$", "ISO", "%Y-%m-%d"),
        # スラッシュ区切り (年先頭 - 日本/アジア式)
        (r"^\d{4}/\d{2}/\d{2}$", "SLASH_YMD", "%Y/%m/%d"),
        # スラッシュ区切り (日先頭 - 欧州式)
        (r"^\d{2}/\d{2}/\d{4}$", "SLASH_DMY", "%d/%m/%Y"),
        # ハイフン区切り (日先頭)
        (r"^\d{2}-\d{2}-\d{4}$", "DASH_DMY", "%d-%m-%Y"),
        # 英語テキスト形式 (Jan 15, 2024)
        (r"^[A-Za-z]{3}\s+\d{1,2},\s*\d{4}$", "TEXT_MDY", "%b %d, %Y"),
        # 英語テキスト形式 (15 Jan 2024)
        (r"^\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}$", "TEXT_DMY", "%d %b %Y"),
        # 日-月名-年 (15-Jan-2024)
        (r"^\d{1,2}-[A-Za-z]{3}-\d{4}$", "MIXED_DMY", "%d-%b-%Y"),
        # 日本語形式
        (r"^\d{4}年\d{1,2}月\d{1,2}日$", "JAPANESE", None),
        # コンパクト形式 (YYYYMMDD)
        (r"^\d{8}$", "COMPACT", "%Y%m%d"),
        # ドット区切り (欧州の一部)
        (r"^\d{2}\.\d{2}\.\d{4}$", "DOT_DMY", "%d.%m.%Y"),
        # ISO datetime (時刻付き)
        (r"^\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}(:\d{2})?", "ISO_DATETIME", None),
    ]

    # 推奨フォーマット設定 (format_name -> display info)
    RECOMMENDED_FORMATS = {
        "ISO": {
            "format": "%Y-%m-%d",
            "example": "2024-01-15",
            "description": "ISO 8601 国際標準",
            "priority": 1,
        },
        "SLASH_YMD": {
            "format": "%Y/%m/%d",
            "example": "2024/01/15",
            "description": "日本/アジア標準",
            "priority": 2,
        },
        "COMPACT": {
            "format": "%Y%m%d",
            "example": "20240115",
            "description": "コンパクト (ソート可能)",
            "priority": 3,
        },
        "SLASH_DMY": {
            "format": "%d/%m/%Y",
            "example": "15/01/2024",
            "description": "欧州式",
            "priority": 4,
        },
        "TEXT_MDY": {
            "format": "%b %d, %Y",
            "example": "Jan 15, 2024",
            "description": "英語 (米国式)",
            "priority": 5,
        },
        "MIXED_DMY": {
            "format": "%d-%b-%Y",
            "example": "15-Jan-2024",
            "description": "日-月名-年",
            "priority": 6,
        },
    }

    # ============================================
    # Case 5: Logic Error
    # ============================================

    def check_range(
        self,
        df: pd.DataFrame,
        column: str,
        min_value: Optional[float] = None,
        max_value: Optional[float] = None
    ) -> RangeCheckReport:
        """範囲チェック"""
        series = df[column]
        violations = pd.Series([False] * len(df))

        if min_value is not None:
            violations |= series < min_value
        if max_value is not None:
            violations |= series > max_value

        invalid_values = series[violations].unique().tolist()

        return RangeCheckReport(
            column=column,
            has_violations=violations.any(),
            violation_count=violations.sum(),
            invalid_values=invalid_values,
            min_value=min_value,
            max_value=max_value
        )

    def check_date_order(
        self,
        df: pd.DataFrame,
        start_column: str,
        end_column: str
    ) -> DateOrderReport:
        """開始日 <= 終了日 のチェック"""
        start_dates = pd.to_datetime(df[start_column], errors="coerce")
        end_dates = pd.to_datetime(df[end_column], errors="coerce")

        violations = start_dates > end_dates
        violation_indices = df.index[violations].tolist()

        return DateOrderReport(
            start_column=start_column,
            end_column=end_column,
            has_violations=violations.any(),
            violation_count=violations.sum(),
            violation_indices=violation_indices
        )

    def check_custom_rule(
        self,
        df: pd.DataFrame,
        rule: str,
        description: str = ""
    ) -> CustomRuleReport:
        """カスタムルールによる検証"""
        try:
            # DataFrameのクエリとして評価
            compliant = df.eval(rule)
            violations = ~compliant
            violation_indices = df.index[violations].tolist()

            return CustomRuleReport(
                rule=rule,
                description=description,
                has_violations=violations.any(),
                violation_count=violations.sum(),
                violation_indices=violation_indices
            )
        except Exception:
            # evalが失敗した場合は空のレポートを返す
            return CustomRuleReport(
                rule=rule,
                description=description,
                has_violations=False,
                violation_count=0
            )

    # ============================================
    # Case 6: Whitespace Issues
    # ============================================

    def check_whitespace(
        self,
        df: pd.DataFrame,
        column: str
    ) -> WhitespaceReport:
        """空白・不可視文字チェック"""
        series = df[column].astype(str)

        # 先頭空白
        leading = series.str.match(r"^\s")
        leading_count = leading.sum()

        # 末尾空白
        trailing = series.str.match(r".*\s$")
        trailing_count = trailing.sum()

        # 不可視文字の検出
        invisible_chars = []

        # タブ
        if series.str.contains(r"\t").any():
            invisible_chars.append("TAB")

        # 改行
        if series.str.contains(r"\n|\r").any():
            invisible_chars.append("NEWLINE")

        # ゼロ幅スペース
        if series.str.contains(r"\u200B|\u200C|\u200D|\uFEFF").any():
            invisible_chars.append("ZERO_WIDTH")

        # Non-breaking space
        if series.str.contains(r"\u00A0").any():
            invisible_chars.append("NBSP")

        # 全角スペース
        has_fullwidth = series.str.contains(r"\u3000|　").any()
        if has_fullwidth:
            invisible_chars.append("FULLWIDTH_SPACE")

        # 影響を受ける行数
        any_issue = (
            leading |
            trailing |
            series.str.contains(r"\t|\n|\r|\u200B|\u00A0|\u3000", regex=True)
        )
        affected_count = any_issue.sum()

        has_issues = (
            leading_count > 0 or
            trailing_count > 0 or
            len(invisible_chars) > 0
        )

        return WhitespaceReport(
            column=column,
            has_whitespace_issues=has_issues,
            leading_space_count=leading_count,
            trailing_space_count=trailing_count,
            has_invisible_chars=len(invisible_chars) > 0,
            invisible_char_types=invisible_chars,
            has_fullwidth_space=has_fullwidth,
            trim_recommended=has_issues,
            affected_row_count=affected_count
        )

    def check_all_whitespace(
        self,
        df: pd.DataFrame
    ) -> Dict[str, WhitespaceReport]:
        """全文字列列の空白チェック"""
        reports = {}

        for col in df.columns:
            if df[col].dtype == object:
                reports[col] = self.check_whitespace(df, col)

        return reports

    # ============================================
    # Case 7: PII Leakage
    # ============================================

    def _is_date_like(self, value: str) -> bool:
        """値が日付形式かどうかを判定"""
        value = value.strip()
        for pattern in self.DATE_EXCLUSION_PATTERNS:
            if re.match(f"^{pattern}$", value):
                return True
        # 年として妥当な範囲（1900-2100）の8桁数字は日付として扱う
        if re.match(r"^\d{8}$", value):
            try:
                year = int(value[:4])
                month = int(value[4:6])
                day = int(value[6:8])
                if 1900 <= year <= 2100 and 1 <= month <= 12 and 1 <= day <= 31:
                    return True
            except ValueError:
                pass
        return False

    def check_pii(
        self,
        df: pd.DataFrame,
        column: str
    ) -> PIIReport:
        """PII検出（日付形式を除外）"""
        series = df[column].astype(str)
        pii_types = set()
        pii_count = 0
        pii_samples = []

        # 日付形式を除外したマスクを作成
        is_date_mask = series.apply(self._is_date_like)

        for pii_type, pattern in self.PII_PATTERNS.items():
            matches = series.str.contains(pattern, regex=True, na=False)
            # 日付形式の値を除外
            matches = matches & ~is_date_mask
            match_count = matches.sum()

            if match_count > 0:
                pii_types.add(pii_type)
                pii_count += match_count

                # サンプル取得（最大3件）
                sample_indices = df.index[matches][:3].tolist()
                for idx in sample_indices:
                    pii_samples.append({
                        "type": pii_type,
                        "index": idx,
                        "value": series[idx][:50] + "..." if len(series[idx]) > 50 else series[idx]
                    })

        # 詳細住所の検出（部屋番号など）
        address_pattern = r"\d+号室|マンション|アパート|ビル\d+"
        detailed_addresses = series.str.contains(address_pattern, regex=True, na=False)
        detailed_address_count = detailed_addresses.sum()

        return PIIReport(
            column=column,
            pii_detected=len(pii_types) > 0,
            pii_count=pii_count,
            pii_types=pii_types,
            pii_samples=pii_samples,
            detailed_address_count=detailed_address_count
        )

    def check_all_pii(
        self,
        df: pd.DataFrame
    ) -> Dict[str, PIIReport]:
        """全列のPIIチェック"""
        reports = {}

        for col in df.columns:
            if df[col].dtype == object:
                report = self.check_pii(df, col)
                if report.pii_detected or report.detailed_address_count > 0:
                    reports[col] = report

        return reports

    # ============================================
    # Case 8: Date Format Inconsistency
    # ============================================

    def check_date_format(
        self,
        df: pd.DataFrame,
        column: str
    ) -> DateFormatReport:
        """日付フォーマットチェック"""
        series = df[column].astype(str)
        format_counts = {}
        parse_errors = 0

        for val in series:
            val_stripped = val.strip() if isinstance(val, str) else val
            if pd.isna(val) or val_stripped in ["", "nan", "None", "NaT"]:
                parse_errors += 1
                continue

            matched = False
            for pattern, format_name, _ in self.DATE_PATTERNS:
                if re.match(pattern, val_stripped):
                    format_counts[format_name] = format_counts.get(format_name, 0) + 1
                    matched = True
                    break

            if not matched:
                parse_errors += 1

        # フォーマット検出（出現数の多い順にソート）
        detected_formats = sorted(format_counts.keys(), key=lambda x: format_counts[x], reverse=True)
        format_count = len(detected_formats)
        is_inconsistent = format_count > 1

        # 推奨フォーマット（最も多いもの）
        recommended_format = None
        if format_counts:
            recommended_format = max(format_counts, key=format_counts.get)

        # サンプル値
        sample_values = {}
        for format_name in detected_formats:
            for pattern, name, _ in self.DATE_PATTERNS:
                if name == format_name:
                    samples = series[series.str.strip().str.match(pattern, na=False)].head(3).tolist()
                    sample_values[format_name] = samples
                    break

        parse_error_rate = parse_errors / len(series) if len(series) > 0 else 0

        return DateFormatReport(
            column=column,
            is_inconsistent=is_inconsistent,
            format_count=format_count,
            detected_formats=detected_formats,
            format_counts=format_counts,
            parse_error_count=parse_errors,
            parse_error_rate=parse_error_rate,
            recommended_format=recommended_format,
            sample_values=sample_values
        )

    def check_all_dates(
        self,
        df: pd.DataFrame,
        columns: Optional[List[str]] = None
    ) -> Dict[str, DateFormatReport]:
        """複数日付列のチェック"""
        if columns is None:
            # 日付っぽい列名を自動検出
            date_keywords = ["date", "time", "at", "_dt", "日"]
            columns = [
                col for col in df.columns
                if any(kw in col.lower() for kw in date_keywords)
            ]

        reports = {}
        for col in columns:
            if col in df.columns:
                reports[col] = self.check_date_format(df, col)

        return reports
