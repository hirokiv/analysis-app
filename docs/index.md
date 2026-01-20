# ML Demo ドキュメント

機械学習による住宅価格予測デモアプリケーションの開発者向けドキュメントです。

## クイックリンク

- [モデル仕様](models/README.md) - 各機械学習モデルの詳細仕様
- [開発者ガイド](developer/DEVELOPER_GUIDE.md) - 開発・拡張のためのガイド

## 利用可能なモデル

| モデル | タスク | 説明 |
|--------|--------|------|
| [線形回帰](models/LINEAR_REGRESSION.md) | 回帰 | 基本的な線形回帰。解釈性が高い |
| [ロジスティック回帰](models/LOGISTIC_REGRESSION.md) | 分類 | 二値分類。確率を出力 |
| [LightGBM](models/LIGHTGBM.md) | 回帰/分類 | 勾配ブースティング決定木。高精度 |

## 技術スタック

- **フロントエンド**: Streamlit
- **バックエンド**: FastAPI (オプション)
- **データベース**: Supabase
- **機械学習**: scikit-learn, LightGBM
- **可視化**: Plotly, Matplotlib

## アクセス

| サービス | URL |
|----------|-----|
| Streamlit アプリ | [http://localhost:8501](http://localhost:8501) |
| このドキュメント | [http://localhost:8502](http://localhost:8502) |
| Supabase Studio | [http://localhost:54343](http://localhost:54343) |
