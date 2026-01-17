-- app_settings テーブル（アプリケーション設定の永続化）
CREATE TABLE IF NOT EXISTS app_settings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    key VARCHAR(100) UNIQUE NOT NULL,
    value JSONB NOT NULL,
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- インデックス
CREATE INDEX IF NOT EXISTS idx_app_settings_key ON app_settings(key);

-- updated_at 自動更新トリガー
DROP TRIGGER IF EXISTS update_app_settings_updated_at ON app_settings;
CREATE TRIGGER update_app_settings_updated_at
    BEFORE UPDATE ON app_settings
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- デフォルト設定の挿入
INSERT INTO app_settings (key, value, description)
VALUES (
    'default_target_name',
    '"PRICE"',
    'デフォルトの目的変数名'
)
ON CONFLICT (key) DO NOTHING;
