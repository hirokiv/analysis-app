"""
Custom Validation Rules - カスタム検証ルール

ユーザー定義の検証ルールを作成・実行する
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Callable
from enum import Enum
import pandas as pd
import numpy as np
import re


class RuleType(Enum):
    """ルールタイプ"""
    RANGE = "range"              # 数値範囲
    REGEX = "regex"              # 正規表現
    ALLOWED_VALUES = "allowed"   # 許可値リスト
    NOT_NULL = "not_null"        # NULL禁止
    UNIQUE = "unique"            # ユニーク制約
    CUSTOM_EXPR = "expression"   # カスタム式
    DATE_RANGE = "date_range"    # 日付範囲
    CROSS_COLUMN = "cross"       # 列間検証


@dataclass
class ValidationRule:
    """検証ルール"""
    rule_id: str
    name: str
    description: str
    rule_type: RuleType
    column: str
    params: Dict[str, Any] = field(default_factory=dict)

    # 検証結果
    is_valid: Optional[bool] = None
    violation_count: int = 0
    violation_rate: float = 0.0
    violation_indices: List[int] = field(default_factory=list)
    violation_samples: List[Any] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "name": self.name,
            "description": self.description,
            "rule_type": self.rule_type.value,
            "column": self.column,
            "params": self.params,
            "is_valid": self.is_valid,
            "violation_count": self.violation_count,
            "violation_rate": self.violation_rate,
        }


# 事前定義されたルールテンプレート
PREDEFINED_RULES = {
    "age_valid": {
        "name": "有効な年齢",
        "description": "年齢が0〜150の範囲内",
        "rule_type": RuleType.RANGE,
        "params": {"min": 0, "max": 150},
        "suggested_columns": ["age", "年齢", "Age"],
    },
    "price_positive": {
        "name": "正の価格",
        "description": "価格が0以上",
        "rule_type": RuleType.RANGE,
        "params": {"min": 0},
        "suggested_columns": ["price", "amount", "cost", "価格", "金額"],
    },
    "email_format": {
        "name": "メールアドレス形式",
        "description": "有効なメールアドレス形式",
        "rule_type": RuleType.REGEX,
        "params": {"pattern": r"^[\w\.-]+@[\w\.-]+\.\w+$"},
        "suggested_columns": ["email", "mail", "メール"],
    },
    "phone_format_jp": {
        "name": "電話番号形式（日本）",
        "description": "日本の電話番号形式",
        "rule_type": RuleType.REGEX,
        "params": {"pattern": r"^0\d{1,4}-?\d{1,4}-?\d{4}$"},
        "suggested_columns": ["phone", "tel", "電話"],
    },
    "postal_code_jp": {
        "name": "郵便番号形式（日本）",
        "description": "日本の郵便番号形式（XXX-XXXX）",
        "rule_type": RuleType.REGEX,
        "params": {"pattern": r"^\d{3}-?\d{4}$"},
        "suggested_columns": ["postal", "zip", "郵便番号"],
    },
    "not_empty": {
        "name": "空欄禁止",
        "description": "NULL/空文字を許可しない",
        "rule_type": RuleType.NOT_NULL,
        "params": {"allow_empty_string": False},
        "suggested_columns": [],
    },
    "unique_id": {
        "name": "ユニークID",
        "description": "重複なし",
        "rule_type": RuleType.UNIQUE,
        "params": {},
        "suggested_columns": ["id", "ID", "code", "コード"],
    },
    "date_not_future": {
        "name": "未来日付禁止",
        "description": "日付が今日以前",
        "rule_type": RuleType.DATE_RANGE,
        "params": {"max": "today"},
        "suggested_columns": ["date", "created", "日付", "作成日"],
    },
    "start_before_end": {
        "name": "開始日 < 終了日",
        "description": "開始日が終了日より前",
        "rule_type": RuleType.CROSS_COLUMN,
        "params": {"operator": "<", "other_column": "end_date"},
        "suggested_columns": ["start_date", "開始日"],
    },
}


class RuleValidator:
    """
    カスタムルールバリデーター
    """

    def __init__(self, df: pd.DataFrame):
        self.df = df

    def validate(self, rule: ValidationRule) -> ValidationRule:
        """ルールを検証"""
        validators = {
            RuleType.RANGE: self._validate_range,
            RuleType.REGEX: self._validate_regex,
            RuleType.ALLOWED_VALUES: self._validate_allowed,
            RuleType.NOT_NULL: self._validate_not_null,
            RuleType.UNIQUE: self._validate_unique,
            RuleType.CUSTOM_EXPR: self._validate_expression,
            RuleType.DATE_RANGE: self._validate_date_range,
            RuleType.CROSS_COLUMN: self._validate_cross_column,
        }

        validator = validators.get(rule.rule_type)
        if validator:
            return validator(rule)
        return rule

    def validate_all(self, rules: List[ValidationRule]) -> List[ValidationRule]:
        """全ルールを検証"""
        return [self.validate(rule) for rule in rules]

    def _validate_range(self, rule: ValidationRule) -> ValidationRule:
        """数値範囲の検証"""
        col = rule.column
        if col not in self.df.columns:
            rule.is_valid = None
            return rule

        series = pd.to_numeric(self.df[col], errors='coerce')
        min_val = rule.params.get("min")
        max_val = rule.params.get("max")

        mask = pd.Series([True] * len(series))
        if min_val is not None:
            mask &= series >= min_val
        if max_val is not None:
            mask &= series <= max_val

        # NaNも違反としてカウント
        mask &= series.notna()

        violations = ~mask
        rule.violation_count = int(violations.sum())
        rule.violation_rate = rule.violation_count / len(self.df) if len(self.df) > 0 else 0
        rule.violation_indices = violations[violations].index.tolist()[:100]
        rule.violation_samples = self.df.loc[rule.violation_indices[:5], col].tolist()
        rule.is_valid = rule.violation_count == 0

        return rule

    def _validate_regex(self, rule: ValidationRule) -> ValidationRule:
        """正規表現の検証"""
        col = rule.column
        if col not in self.df.columns:
            rule.is_valid = None
            return rule

        pattern = rule.params.get("pattern", "")
        series = self.df[col].astype(str)

        try:
            matches = series.str.match(pattern, na=False)
            violations = ~matches & series.notna() & (series != "nan")

            rule.violation_count = int(violations.sum())
            rule.violation_rate = rule.violation_count / len(self.df) if len(self.df) > 0 else 0
            rule.violation_indices = violations[violations].index.tolist()[:100]
            rule.violation_samples = self.df.loc[rule.violation_indices[:5], col].tolist()
            rule.is_valid = rule.violation_count == 0
        except re.error:
            rule.is_valid = None

        return rule

    def _validate_allowed(self, rule: ValidationRule) -> ValidationRule:
        """許可値リストの検証"""
        col = rule.column
        if col not in self.df.columns:
            rule.is_valid = None
            return rule

        allowed = rule.params.get("values", [])
        series = self.df[col]

        violations = ~series.isin(allowed) & series.notna()

        rule.violation_count = int(violations.sum())
        rule.violation_rate = rule.violation_count / len(self.df) if len(self.df) > 0 else 0
        rule.violation_indices = violations[violations].index.tolist()[:100]
        rule.violation_samples = self.df.loc[rule.violation_indices[:5], col].tolist()
        rule.is_valid = rule.violation_count == 0

        return rule

    def _validate_not_null(self, rule: ValidationRule) -> ValidationRule:
        """NULL禁止の検証"""
        col = rule.column
        if col not in self.df.columns:
            rule.is_valid = None
            return rule

        allow_empty = rule.params.get("allow_empty_string", True)
        series = self.df[col]

        violations = series.isna()
        if not allow_empty:
            violations |= series.astype(str).str.strip() == ""

        rule.violation_count = int(violations.sum())
        rule.violation_rate = rule.violation_count / len(self.df) if len(self.df) > 0 else 0
        rule.violation_indices = violations[violations].index.tolist()[:100]
        rule.is_valid = rule.violation_count == 0

        return rule

    def _validate_unique(self, rule: ValidationRule) -> ValidationRule:
        """ユニーク制約の検証"""
        col = rule.column
        if col not in self.df.columns:
            rule.is_valid = None
            return rule

        series = self.df[col]
        duplicates = series.duplicated(keep=False)

        rule.violation_count = int(duplicates.sum())
        rule.violation_rate = rule.violation_count / len(self.df) if len(self.df) > 0 else 0
        rule.violation_indices = duplicates[duplicates].index.tolist()[:100]
        rule.violation_samples = series[duplicates].unique()[:5].tolist()
        rule.is_valid = rule.violation_count == 0

        return rule

    def _validate_expression(self, rule: ValidationRule) -> ValidationRule:
        """カスタム式の検証"""
        col = rule.column
        expr = rule.params.get("expression", "")

        if not expr:
            rule.is_valid = None
            return rule

        try:
            # 安全な評価のため、限定された変数のみ使用
            local_vars = {
                "df": self.df,
                "col": self.df[col] if col in self.df.columns else None,
                "pd": pd,
                "np": np,
            }

            # 式を評価
            result = eval(expr, {"__builtins__": {}}, local_vars)

            if isinstance(result, pd.Series):
                violations = ~result
                rule.violation_count = int(violations.sum())
                rule.violation_rate = rule.violation_count / len(self.df) if len(self.df) > 0 else 0
                rule.violation_indices = violations[violations].index.tolist()[:100]
                rule.is_valid = rule.violation_count == 0
            else:
                rule.is_valid = bool(result)

        except Exception as e:
            rule.is_valid = None
            rule.violation_samples = [str(e)]

        return rule

    def _validate_date_range(self, rule: ValidationRule) -> ValidationRule:
        """日付範囲の検証"""
        col = rule.column
        if col not in self.df.columns:
            rule.is_valid = None
            return rule

        series = pd.to_datetime(self.df[col], errors='coerce')
        min_date = rule.params.get("min")
        max_date = rule.params.get("max")

        # 特殊値の処理
        if min_date == "today":
            min_date = pd.Timestamp.now().normalize()
        elif isinstance(min_date, str):
            min_date = pd.to_datetime(min_date)

        if max_date == "today":
            max_date = pd.Timestamp.now().normalize()
        elif isinstance(max_date, str):
            max_date = pd.to_datetime(max_date)

        mask = pd.Series([True] * len(series))
        if min_date is not None:
            mask &= series >= min_date
        if max_date is not None:
            mask &= series <= max_date

        violations = ~mask & series.notna()

        rule.violation_count = int(violations.sum())
        rule.violation_rate = rule.violation_count / len(self.df) if len(self.df) > 0 else 0
        rule.violation_indices = violations[violations].index.tolist()[:100]
        rule.violation_samples = self.df.loc[rule.violation_indices[:5], col].tolist()
        rule.is_valid = rule.violation_count == 0

        return rule

    def _validate_cross_column(self, rule: ValidationRule) -> ValidationRule:
        """列間検証"""
        col = rule.column
        other_col = rule.params.get("other_column")
        operator = rule.params.get("operator", "<")

        if col not in self.df.columns or other_col not in self.df.columns:
            rule.is_valid = None
            return rule

        col1 = self.df[col]
        col2 = self.df[other_col]

        # 日付型に変換を試みる
        try:
            col1 = pd.to_datetime(col1, errors='coerce')
            col2 = pd.to_datetime(col2, errors='coerce')
        except:
            pass

        operators = {
            "<": col1 < col2,
            "<=": col1 <= col2,
            ">": col1 > col2,
            ">=": col1 >= col2,
            "==": col1 == col2,
            "!=": col1 != col2,
        }

        if operator not in operators:
            rule.is_valid = None
            return rule

        valid_mask = operators[operator]
        violations = ~valid_mask & col1.notna() & col2.notna()

        rule.violation_count = int(violations.sum())
        rule.violation_rate = rule.violation_count / len(self.df) if len(self.df) > 0 else 0
        rule.violation_indices = violations[violations].index.tolist()[:100]
        rule.is_valid = rule.violation_count == 0

        return rule


class RuleManager:
    """
    ルール管理マネージャー
    """

    def __init__(self):
        self.rules: List[ValidationRule] = []

    def add_rule(self, rule: ValidationRule):
        """ルールを追加"""
        self.rules.append(rule)

    def remove_rule(self, rule_id: str):
        """ルールを削除"""
        self.rules = [r for r in self.rules if r.rule_id != rule_id]

    def get_rule(self, rule_id: str) -> Optional[ValidationRule]:
        """ルールを取得"""
        for rule in self.rules:
            if rule.rule_id == rule_id:
                return rule
        return None

    def create_from_template(
        self,
        template_id: str,
        column: str,
        rule_id: Optional[str] = None
    ) -> Optional[ValidationRule]:
        """テンプレートからルールを作成"""
        if template_id not in PREDEFINED_RULES:
            return None

        template = PREDEFINED_RULES[template_id]
        rule = ValidationRule(
            rule_id=rule_id or f"{template_id}_{column}",
            name=template["name"],
            description=template["description"],
            rule_type=template["rule_type"],
            column=column,
            params=template["params"].copy(),
        )
        return rule

    def suggest_rules(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """DataFrameに基づいてルールを提案"""
        suggestions = []

        for col in df.columns:
            col_lower = col.lower()

            for template_id, template in PREDEFINED_RULES.items():
                suggested_cols = template.get("suggested_columns", [])

                # 列名がテンプレートの推奨列名に一致するか
                if any(s.lower() in col_lower or col_lower in s.lower() for s in suggested_cols):
                    suggestions.append({
                        "template_id": template_id,
                        "column": col,
                        "name": template["name"],
                        "description": template["description"],
                    })

        return suggestions

    def validate_all(self, df: pd.DataFrame) -> List[ValidationRule]:
        """全ルールを検証"""
        validator = RuleValidator(df)
        return validator.validate_all(self.rules)

    def get_summary(self) -> Dict[str, Any]:
        """ルールサマリーを取得"""
        total = len(self.rules)
        passed = sum(1 for r in self.rules if r.is_valid == True)
        failed = sum(1 for r in self.rules if r.is_valid == False)
        not_run = sum(1 for r in self.rules if r.is_valid is None)

        return {
            "total_rules": total,
            "passed": passed,
            "failed": failed,
            "not_run": not_run,
            "pass_rate": passed / total if total > 0 else 0,
        }

    def to_list(self) -> List[Dict[str, Any]]:
        """ルールリストを辞書形式で取得"""
        return [r.to_dict() for r in self.rules]

    def from_list(self, rules_list: List[Dict[str, Any]]):
        """辞書リストからルールを復元"""
        self.rules = []
        for r in rules_list:
            rule = ValidationRule(
                rule_id=r["rule_id"],
                name=r["name"],
                description=r["description"],
                rule_type=RuleType(r["rule_type"]),
                column=r["column"],
                params=r.get("params", {}),
            )
            self.rules.append(rule)
