データクレンジング・ドリフト検知エンジンの品質を保証するための `pytest` 設計仕様書を提案します。

この設計は、**「テストデータ生成ロジック（フィクスチャ）」**と**「検知ロジックのテスト」**を分離し、追加の異常パターンが増えても容易に拡張できる構成にします。

---

# テスト設計仕様書: Data Cleansing & Drift Detector

## 1. ディレクトリ構成

テストコードとデータ生成ロジックを整理し、CI/CDパイプライン（AWS CodeBuild等）で実行しやすい構成にします。

```text
project_root/
├── src/
│   ├── detectors/          # 検知ロジック本体
│   │   ├── drift.py        # 分布変化 (PSI, Chi2)
│   │   ├── schema.py       # 型, ラベル, Cardinality
│   │   └── quality.py      # 空白, PII, 日付, Logic
│   └── app.py              # アプリのエントリーポイント
├── tests/
│   ├── conftest.py         # 共通フィクスチャ（データ生成ロジックはここ）
│   ├── test_schema_drift.py  # Case 1, 3, 4
│   ├── test_distribution.py  # Case 2
│   └── test_data_quality.py  # Case 5, 6, 7, 8
└── pytest.ini              # 設定ファイル

```

---

## 2. テストデータ戦略 (Fixtures)

CSVファイルを静的に置くのではなく、**`conftest.py` 内で前述のデータ生成コードを動的に実行し、DataFrameをフィクスチャとして供給**します。これにより、シード値を変更したランダムテストや、データ量を変えた負荷テストが可能になります。

### `conftest.py` の設計イメージ

```python
import pytest
import pandas as pd
import numpy as np
# (前述のデータ生成ロジックをインポートまたは記述)

@pytest.fixture(scope="session")
def dataset_generator():
    """テストケース名を受け取り、(df_ref, df_cur) のタプルを返すファクトリ"""
    def _generator(case_name):
        if case_name == "case1":
            # ... Case 1生成ロジック ...
            return df_ref, df_cur
        # ... 他のCase分岐 ...
    return _generator

```

---

## 3. テストケース詳細仕様

各ケースに対して、「何を検証するか（Assertion）」の定義です。検知エンジンは `ValidationResult` オブジェクト（検知有無、重大度、メタデータ）を返すと仮定します。

### Group A: スキーマ・構造変化 (test_schema_drift.py)

| テストID | 対象ケース | テスト関数名 | 入力データ | 期待されるAssertion |
| --- | --- | --- | --- | --- |
| **T-01** | **Case 1: Label Chaos** | `test_new_label_detection` | `case1` data | ・`result.has_error` is True<br>

<br>・検知タイプが `NEW_LABEL` であること<br>

<br>・`diff` に 'Unknown' 等が含まれること |
| **T-02** | **Case 3: Cardinality** | `test_cardinality_explosion` | `case3` data | ・`result.has_warning` is True<br>

<br>・検知タイプが `HIGH_CARDINALITY` であること<br>

<br>・ユニーク数が閾値(例:50)を超えていること |
| **T-03** | **Case 4: Type/Null** | `test_type_corruption` | `case4` data | ・`result.has_error` is True<br>

<br>・検知タイプが `TYPE_MISMATCH` または `NULL_SPIKE` であること<br>

<br>・数値カラムに文字列検知 |

### Group B: 分布変化 (test_distribution.py)

| テストID | 対象ケース | テスト関数名 | 入力データ | 期待されるAssertion |
| --- | --- | --- | --- | --- |
| **T-04** | **Case 2: Silent Drift** | `test_psi_drift_alert` | `case2` data | ・`result.drift_score` (PSI) > 0.25 (危険域)<br>

<br>・p値 < 0.05 (有意差あり)<br>

<br>・ラベルセット自体に差分がないこと（純粋なドリフトである確認） |

### Group C: データ品質・セキュリティ (test_data_quality.py)

| テストID | 対象ケース | テスト関数名 | 入力データ | 期待されるAssertion |
| --- | --- | --- | --- | --- |
| **T-05** | **Case 5: Logic Error** | `test_custom_logic_validation` | `case5` data | ・カスタムルール `age < 25` を注入して実行<br>

<br>・違反行数が想定数（生成ロジック依存）と一致すること |
| **T-06** | **Case 6: Whitespace** | `test_invisible_whitespace` | `case6` data | ・`result.has_warning` is True<br>

<br>・トリム提案フラグが `True` であること<br>

<br>・影響を受けるカラムが特定されていること |
| **T-07** | **Case 7: PII Leakage** | `test_pii_detection` | `case7` data | ・`result.pii_detected` is True<br>

<br>・検出カテゴリに `PHONE` や `EMAIL` が含まれること |
| **T-08** | **Case 8: Date Format** | `test_date_format_inconsistency` | `case8` data | ・`result.parse_error_rate` > 0<br>

<br>・複数のフォーマットパターンが検出されること |

---

## 4. 実装コード例 (スケルトン)

実際の `pytest` コードのイメージです。

```python
# tests/test_schema_drift.py
import pytest
from src.detectors import SchemaDetector # 自作検知クラスの仮定

class TestSchemaDrift:
    
    @pytest.fixture
    def detector(self):
        return SchemaDetector()

    def test_case1_label_chaos(self, detector, dataset_generator):
        """Case 1: 未知のラベルと表記ゆれを検出できるか"""
        df_ref, df_cur = dataset_generator("case1")
        
        # 実行
        report = detector.check_labels(df_ref, df_cur, column="category")
        
        # 検証
        assert report.status == "WARNING"
        assert "Unknown" in report.new_labels
        assert "ELECTRONICS" in report.new_labels
        # Fuzzy matchの提案が含まれているか
        assert any(prop['original'] == 'Elec' for prop in report.fuzzy_proposals)

    def test_case3_cardinality_boom(self, detector, dataset_generator):
        """Case 3: カーディナリティ爆発を検出してガードするか"""
        df_ref, df_cur = dataset_generator("case3")
        
        report = detector.check_cardinality(df_cur, column="location", threshold=100)
        
        assert report.is_high_cardinality is True
        assert report.unique_count > 100
        # レポートに推奨アクション（Top-N表示など）が含まれるか
        assert report.recommendation == "SHOW_TOP_N_ONLY"

```

```python
# tests/test_distribution.py
import pytest
from src.detectors import DriftDetector

class TestDistribution:
    
    def test_case2_silent_drift(self, dataset_generator):
        """Case 2: PSIによるサイレントドリフト検知"""
        df_ref, df_cur = dataset_generator("case2")
        drift_detector = DriftDetector()
        
        result = drift_detector.calculate_psi(df_ref, df_cur, column="user_segment")
        
        # PSI > 0.2 は大幅な変化ありとみなす一般的基準
        assert result.psi_value > 0.2
        assert result.has_drift is True
        # 最も寄与したカテゴリが特定できているか
        assert result.top_contributing_category == "Premium"

```

## 5. CI/CD連携（AWS CodeBuild）の設定

AWSへデプロイする前に、このテストスイートをCodeBuildで回すための `buildspec.yml` の例です。

```yaml
version: 0.2

phases:
  install:
    runtime-versions:
      python: 3.11
    commands:
      - pip install -r requirements.txt
      - pip install pytest pytest-cov
  build:
    commands:
      # 全テスト実行 & カバレッジレポート出力
      - pytest tests/ --cov=src --cov-report=xml
reports:
  pytest_reports:
    files:
      - coverage.xml
    file-format: COBERTURAXML

```

### 推奨事項

* **Parametrization:** 特に Case 2 (PSI) や Case 4 (型) は、閾値を変えて（PSI=0.1, 0.25など）テストするために `@pytest.mark.parametrize` を活用してください。
* **Snapshot Testing:** レポート（HTMLやJSON）の出力形式が変わっていないかを確認するため、`pytest-snapshot` などを使って出力結果のスナップショットテストを行うと、UIの回帰テストにもなります。