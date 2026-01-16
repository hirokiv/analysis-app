#!/usr/bin/env python3
"""
データベースセットアップスクリプト
Supabaseローカル環境のテーブルを作成します
"""
import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

# Supabase ローカルのデータベースURL
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:54342/postgres")

# テーブル作成SQL
CREATE_TABLES_SQL = """
-- datasets テーブル
CREATE TABLE IF NOT EXISTS datasets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    description TEXT,
    data JSONB NOT NULL,
    feature_names TEXT[] NOT NULL,
    target_name VARCHAR(100) NOT NULL DEFAULT 'target',
    row_count INTEGER NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- models テーブル
CREATE TABLE IF NOT EXISTS models (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id UUID REFERENCES datasets(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    model_type VARCHAR(50) NOT NULL DEFAULT 'linear_regression',
    coefficients JSONB,
    intercept FLOAT,
    r2_score FLOAT,
    mse FLOAT,
    mae FLOAT,
    features_used TEXT[] NOT NULL,
    test_size FLOAT DEFAULT 0.2,
    model_binary BYTEA,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- predictions テーブル
CREATE TABLE IF NOT EXISTS predictions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    model_id UUID REFERENCES models(id) ON DELETE CASCADE,
    input_features JSONB NOT NULL,
    predicted_value FLOAT NOT NULL,
    actual_value FLOAT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- app_settings テーブル（アプリケーション設定の永続化）
CREATE TABLE IF NOT EXISTS app_settings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    key VARCHAR(100) UNIQUE NOT NULL,
    value JSONB NOT NULL,
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- user_sessions テーブル（ユーザーセッション状態の永続化）
CREATE TABLE IF NOT EXISTS user_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id VARCHAR(100) UNIQUE NOT NULL,
    state_data JSONB NOT NULL DEFAULT '{}',
    df_json JSONB,
    df_original_json JSONB,
    model_binary BYTEA,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    expires_at TIMESTAMP WITH TIME ZONE DEFAULT (NOW() + INTERVAL '24 hours')
);

-- インデックス
CREATE INDEX IF NOT EXISTS idx_models_dataset_id ON models(dataset_id);
CREATE INDEX IF NOT EXISTS idx_predictions_model_id ON predictions(model_id);
CREATE INDEX IF NOT EXISTS idx_datasets_created_at ON datasets(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_models_created_at ON models(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_app_settings_key ON app_settings(key);
CREATE INDEX IF NOT EXISTS idx_user_sessions_session_id ON user_sessions(session_id);
CREATE INDEX IF NOT EXISTS idx_user_sessions_expires_at ON user_sessions(expires_at);

-- updated_at 自動更新トリガー関数
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

-- datasets用トリガー
DROP TRIGGER IF EXISTS update_datasets_updated_at ON datasets;
CREATE TRIGGER update_datasets_updated_at
    BEFORE UPDATE ON datasets
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- app_settings用トリガー
DROP TRIGGER IF EXISTS update_app_settings_updated_at ON app_settings;
CREATE TRIGGER update_app_settings_updated_at
    BEFORE UPDATE ON app_settings
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- user_sessions用トリガー
DROP TRIGGER IF EXISTS update_user_sessions_updated_at ON user_sessions;
CREATE TRIGGER update_user_sessions_updated_at
    BEFORE UPDATE ON user_sessions
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- 期限切れセッションを削除する関数
CREATE OR REPLACE FUNCTION cleanup_expired_sessions()
RETURNS INTEGER AS $$
DECLARE
    deleted_count INTEGER;
BEGIN
    DELETE FROM user_sessions WHERE expires_at < NOW();
    GET DIAGNOSTICS deleted_count = ROW_COUNT;
    RETURN deleted_count;
END;
$$ LANGUAGE plpgsql;
"""

# デフォルト設定の挿入SQL
INSERT_DEFAULTS_SQL = """
INSERT INTO app_settings (key, value, description)
VALUES ('default_target_name', '"PRICE"', 'デフォルトの目的変数名')
ON CONFLICT (key) DO NOTHING;

INSERT INTO app_settings (key, value, description)
VALUES (
    'available_models',
    '{
        "linear_regression": {
            "name": "線形回帰 (Linear Regression)",
            "description": "基本的な線形回帰モデル。連続値の予測に使用。解釈性が高い。",
            "task_type": "regression",
            "has_equation": true
        },
        "logistic_regression": {
            "name": "ロジスティック回帰 (Logistic Regression)",
            "description": "二値分類モデル。目的変数を二値化して使用。確率を出力。",
            "task_type": "classification",
            "has_equation": true
        },
        "lightgbm_regressor": {
            "name": "LightGBM (回帰)",
            "description": "勾配ブースティング決定木。高精度だが解釈性が低い。",
            "task_type": "regression",
            "has_equation": false
        },
        "lightgbm_classifier": {
            "name": "LightGBM (分類)",
            "description": "勾配ブースティング決定木。高精度な二値分類。",
            "task_type": "classification",
            "has_equation": false
        }
    }',
    '利用可能なモデル定義'
)
ON CONFLICT (key) DO NOTHING;
"""


def setup_database():
    """データベースをセットアップ"""
    print(f"🔗 データベースに接続中: {DATABASE_URL}")

    try:
        conn = psycopg2.connect(DATABASE_URL)
        conn.autocommit = True
        cursor = conn.cursor()

        print("📦 テーブルを作成中...")
        cursor.execute(CREATE_TABLES_SQL)
        print("✅ テーブル作成完了")

        print("⚙️ デフォルト設定を挿入中...")
        cursor.execute(INSERT_DEFAULTS_SQL)
        print("✅ デフォルト設定挿入完了")

        # テーブル一覧を表示
        cursor.execute("""
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'public'
            ORDER BY table_name;
        """)
        tables = cursor.fetchall()
        print("\n📋 作成されたテーブル:")
        for table in tables:
            print(f"  - {table[0]}")

        cursor.close()
        conn.close()
        print("\n✅ データベースセットアップ完了!")

    except Exception as e:
        print(f"❌ エラー: {e}")
        raise


if __name__ == "__main__":
    setup_database()
