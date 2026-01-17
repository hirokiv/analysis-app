# Cleansing Module

データクレンジング・品質管理のためのStreamlitアプリケーション

## ディレクトリ構成

```
cleansing/
├── lib/                    # ビジネスロジック
│   ├── analysis/           # 分析・検出
│   │   ├── drift.py        # ドリフト検出 (PSI, ラベル変化)
│   │   ├── issue_analyzer.py # 問題検出 (統合スキャナー)
│   │   ├── quality.py      # 品質チェック (PII, 空白, 日付)
│   │   └── schema.py       # スキーマ検出 (型, カーディナリティ)
│   ├── data/               # データ処理
│   │   ├── database.py     # Supabase連携
│   │   ├── file_reader.py  # ファイル読み込み (CSV, Excel, JSON)
│   │   ├── recipe.py       # 変換レシピ管理
│   │   ├── sample_data.py  # サンプルデータ生成
│   │   └── transforms.py   # データ変換操作
│   ├── fix/                # 修正関連
│   │   ├── fix_executor.py # 修正実行・プレビュー
│   │   ├── fix_history.py  # Undo/Redo履歴管理
│   │   ├── fix_recommender.py # 修正提案生成
│   │   └── fix_types.py    # 型定義 (FixRecommendation等)
│   └── rules/              # カスタムルール
│       └── custom_rules.py # ユーザー定義バリデーションルール
├── views/                  # UI コンポーネント
│   ├── overview.py         # Overview タブ (メイン)
│   ├── drift.py            # Drift タブ
│   ├── workspace.py        # Workspace タブ
│   ├── export.py           # Export タブ
│   ├── batch_fix.py        # 一括修正パネル
│   ├── issue_cards.py      # 問題カード表示
│   ├── charts.py           # 分布比較チャート
│   ├── time_comparison.py  # 時系列比較設定
│   ├── threshold_settings.py # しきい値設定
│   ├── drift_results.py    # ドリフト結果表示
│   ├── fix_history_ui.py   # 修正履歴UI
│   └── components.py       # 共通UIコンポーネント
└── tests/                  # テスト
    ├── test_drift_detection.py
    ├── test_fix_recommender.py
    ├── test_issue_analyzer.py
    ├── test_transforms.py
    └── ...
```

## 主要機能

### 1. 問題検出 (Issue Analyzer)
- 空白・不可視文字の検出
- PII (個人情報) の検出
- 型不整合・NULL急増の検出
- カーディナリティ爆発の検出
- 表記ゆれの検出

### 2. ドリフト検出 (Drift Detection)
- PSI (Population Stability Index) による分布変化検出
- 新規/消失ラベルの検出
- 類似ラベル (表記ゆれ候補) の提案
- 時系列比較 (同一ファイル内の期間比較)

### 3. 修正提案 (Fix Recommender)
- 問題に応じた修正オプションの自動生成
- リスクレベル表示 (Safe/Low/Medium/High)
- 修正前後のプレビュー
- 一括修正 (チェックボックス選択式)

### 4. 変換レシピ (Recipe)
- 変換操作の記録・再生
- JSON形式でのエクスポート/インポート
- Undo/Redo サポート

## 使い方

```bash
# テスト実行
uv run pytest cleansing/tests/ -v

# アプリ起動
uv run streamlit run streamlit_app.py
```

## インポート例

```python
# lib/__init__.py から統一的にインポート可能
from cleansing.lib import (
    IssueAnalyzer,
    DriftDetector,
    FixRecommender,
    FixExecutor,
    TransformEngine,
    RecipeManager,
)
```
