# Backend Makefile

.PHONY: run run-all api test clean migrate migrate-list migrate-push docs docs-build

# デフォルト: アプリ起動
run:
	uv run streamlit run streamlit_app.py

# FastAPI サーバー起動
api:
	uv run uvicorn app.main:app --reload --port 8000

# 全サービス同時起動 (Streamlit + FastAPI + MkDocs)
run-all:
	@echo "Starting Streamlit (8501), FastAPI (8000), MkDocs (8080)..."
	@uv run mkdocs serve -f ../mkdocs.yml &
	@uv run uvicorn app.main:app --reload --port 8000 &
	@uv run streamlit run streamlit_app.py

# ドキュメントサーバー起動 (ポート8080)
docs:
	uv run mkdocs serve -f ../mkdocs.yml

# ドキュメントビルド
docs-build:
	uv run mkdocs build -f ../mkdocs.yml

# テスト実行
test:
	uv run pytest cleansing/tests/ -v

# 短いテスト出力
test-quick:
	uv run pytest cleansing/tests/ -q

# Supabase ローカル起動
supabase-start:
	supabase start

# Supabase ローカル停止
supabase-stop:
	supabase stop

# マイグレーション一覧
migrate-list:
	uv run python scripts/migrate.py --list

# マイグレーション実行 (リモート)
migrate:
	uv run python scripts/migrate.py

# マイグレーション実行 (supabase db push)
migrate-push:
	uv run python scripts/migrate.py --push

# マイグレーション実行 (ローカル)
migrate-local:
	supabase db push --local

# 依存関係インストール
install:
	uv sync

# ヘルプ
help:
	@echo "使用可能なコマンド:"
	@echo "  make run           - Streamlit アプリ起動 (ポート8501)"
	@echo "  make api           - FastAPI サーバー起動 (ポート8000)"
	@echo "  make run-all       - 全サービス起動 (App + API + Docs)"
	@echo "  make docs          - MkDocs ドキュメント起動 (ポート8080)"
	@echo "  make docs-build    - ドキュメントビルド (site/)"
	@echo "  make test          - テスト実行"
	@echo "  make install       - 依存関係インストール"
	@echo "  make migrate       - マイグレーション実行 (リモート)"
	@echo "  make migrate-list  - マイグレーション一覧"
	@echo "  make migrate-local - ローカルDBへマイグレーション"
	@echo "  make supabase-start- Supabase ローカル起動"
	@echo ""
	@echo "ポート割り当て:"
	@echo "  8000 - FastAPI (make api)"
	@echo "  8501 - Streamlit (make run)"
	@echo "  8080 - MkDocs (make docs)"
