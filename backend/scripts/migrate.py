#!/usr/bin/env python3
"""
Supabase Migration Script

Supabase CLI を使用してマイグレーションを実行します。
DATABASE_URL 不要 - Supabase プロジェクトリンクで認証

Usage:
    uv run python scripts/migrate.py          # 全マイグレーション実行
    uv run python scripts/migrate.py --list   # マイグレーション一覧
    uv run python scripts/migrate.py --push   # supabase db push 実行

Prerequisites:
    1. supabase CLI インストール: brew install supabase/tap/supabase
    2. ログイン: supabase login
    3. プロジェクトリンク: supabase link --project-ref <project-ref>
"""

import subprocess
import sys
import argparse
from pathlib import Path


def get_migrations_dir() -> Path:
    """Get migrations directory path"""
    backend_dir = Path(__file__).parent.parent
    project_root = backend_dir.parent
    migrations_dir = project_root / "supabase" / "migrations"

    if not migrations_dir.exists():
        print(f"Error: Migrations directory not found: {migrations_dir}")
        sys.exit(1)

    return migrations_dir


def get_project_root() -> Path:
    """Get project root directory"""
    return Path(__file__).parent.parent.parent


def check_supabase_cli() -> bool:
    """Check if Supabase CLI is installed"""
    try:
        result = subprocess.run(
            ["supabase", "--version"],
            capture_output=True,
            text=True
        )
        return result.returncode == 0
    except FileNotFoundError:
        return False


def list_migrations(migrations_dir: Path) -> list[Path]:
    """List all SQL migration files"""
    return sorted(migrations_dir.glob("*.sql"))


def run_db_push() -> bool:
    """Run supabase db push"""
    project_root = get_project_root()

    print("Running: supabase db push")
    print("-" * 60)

    result = subprocess.run(
        ["supabase", "db", "push"],
        cwd=project_root,
        text=True
    )

    return result.returncode == 0


def run_migration_up() -> bool:
    """Run supabase migration up"""
    project_root = get_project_root()

    print("Running: supabase migration up")
    print("-" * 60)

    result = subprocess.run(
        ["supabase", "migration", "up", "--linked"],
        cwd=project_root,
        text=True
    )

    return result.returncode == 0


def check_link_status() -> bool:
    """Check if project is linked"""
    project_root = get_project_root()

    result = subprocess.run(
        ["supabase", "status"],
        cwd=project_root,
        capture_output=True,
        text=True
    )

    return result.returncode == 0


def main():
    parser = argparse.ArgumentParser(
        description="Run Supabase migrations using Supabase CLI"
    )
    parser.add_argument(
        "--list", "-l",
        action="store_true",
        help="List available migrations"
    )
    parser.add_argument(
        "--push", "-p",
        action="store_true",
        help="Run 'supabase db push' (applies schema changes)"
    )
    args = parser.parse_args()

    migrations_dir = get_migrations_dir()

    # List migrations
    if args.list:
        print("Available migrations:")
        for m in list_migrations(migrations_dir):
            print(f"  - {m.name}")
        return

    # Check Supabase CLI
    if not check_supabase_cli():
        print("Error: Supabase CLI not found")
        print("\nInstall with:")
        print("  brew install supabase/tap/supabase")
        print("\nThen login and link:")
        print("  supabase login")
        print("  supabase link --project-ref <your-project-ref>")
        sys.exit(1)

    # Run migration
    print("=" * 60)
    print("Supabase Migration")
    print("=" * 60)

    migrations = list_migrations(migrations_dir)
    print(f"\nFound {len(migrations)} migration(s):")
    for m in migrations:
        print(f"  - {m.name}")
    print()

    if args.push:
        success = run_db_push()
    else:
        success = run_migration_up()

    if success:
        print("\n✓ Migration completed successfully")
    else:
        print("\n✗ Migration failed")
        print("\nTroubleshooting:")
        print("  1. Check if logged in: supabase login")
        print("  2. Check if linked: supabase link --project-ref <ref>")
        print("  3. Check status: supabase status")
        sys.exit(1)


if __name__ == "__main__":
    main()
