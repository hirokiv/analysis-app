# Backend Makefile

.PHONY: run test clean migrate migrate-list migrate-push

# デフォルト: アプリ起動
run:
	uv run streamlit run model_learning.py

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
	@echo "  make run          - Streamlit アプリ起動"
	@echo "  make test         - テスト実行"
	@echo "  make install      - 依存関係インストール"
	@echo "  make migrate      - マイグレーション実行 (リモート)"
	@echo "  make migrate-list - マイグレーション一覧"
	@echo "  make migrate-local- ローカルDBへマイグレーション"
	@echo "  make supabase-start - Supabase ローカル起動"
