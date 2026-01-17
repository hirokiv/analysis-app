-- Migration: 003_create_cleansing_tables
-- Description: データクレンジングアプリ用テーブル作成

-- Enable UUID extension if not exists
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ========================================
-- 1. cleansing_projects - プロジェクト管理
-- ========================================
CREATE TABLE IF NOT EXISTS cleansing_projects (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    description TEXT,
    created_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    status VARCHAR(50) DEFAULT 'active',
    settings JSONB DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_cleansing_projects_status ON cleansing_projects(status);
CREATE INDEX IF NOT EXISTS idx_cleansing_projects_created_by ON cleansing_projects(created_by);

-- ========================================
-- 2. cleansing_datasets - データセット情報
-- ========================================
CREATE TABLE IF NOT EXISTS cleansing_datasets (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID REFERENCES cleansing_projects(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    file_name VARCHAR(255),
    file_size BIGINT,
    row_count INTEGER,
    column_count INTEGER,
    columns_info JSONB,
    upload_at TIMESTAMP DEFAULT NOW(),
    dataset_type VARCHAR(50) DEFAULT 'current',
    profiling_result JSONB,
    statistics JSONB
);

CREATE INDEX IF NOT EXISTS idx_cleansing_datasets_project ON cleansing_datasets(project_id);
CREATE INDEX IF NOT EXISTS idx_cleansing_datasets_type ON cleansing_datasets(dataset_type);

-- ========================================
-- 3. cleansing_recipes - 変換レシピ
-- ========================================
CREATE TABLE IF NOT EXISTS cleansing_recipes (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID REFERENCES cleansing_projects(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    version INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT true,
    steps JSONB NOT NULL DEFAULT '[]',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    created_by VARCHAR(100),
    last_applied_at TIMESTAMP,
    apply_count INTEGER DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_cleansing_recipes_project ON cleansing_recipes(project_id);
CREATE INDEX IF NOT EXISTS idx_cleansing_recipes_active ON cleansing_recipes(is_active);
CREATE UNIQUE INDEX IF NOT EXISTS idx_cleansing_recipes_version ON cleansing_recipes(project_id, name, version);

-- ========================================
-- 4. cleansing_recipe_history - レシピ実行履歴
-- ========================================
CREATE TABLE IF NOT EXISTS cleansing_recipe_history (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    recipe_id UUID REFERENCES cleansing_recipes(id) ON DELETE CASCADE,
    dataset_id UUID REFERENCES cleansing_datasets(id) ON DELETE SET NULL,
    executed_at TIMESTAMP DEFAULT NOW(),
    execution_time_ms INTEGER,
    status VARCHAR(50),
    rows_processed INTEGER,
    rows_affected INTEGER,
    errors JSONB,
    output_file_path TEXT,
    output_statistics JSONB
);

CREATE INDEX IF NOT EXISTS idx_cleansing_history_recipe ON cleansing_recipe_history(recipe_id);
CREATE INDEX IF NOT EXISTS idx_cleansing_history_executed ON cleansing_recipe_history(executed_at DESC);

-- ========================================
-- 5. cleansing_drift_reports - ドリフト検出結果
-- ========================================
CREATE TABLE IF NOT EXISTS cleansing_drift_reports (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID REFERENCES cleansing_projects(id) ON DELETE CASCADE,
    current_dataset_id UUID REFERENCES cleansing_datasets(id),
    reference_dataset_id UUID REFERENCES cleansing_datasets(id),
    created_at TIMESTAMP DEFAULT NOW(),
    overall_drift_score FLOAT,
    column_reports JSONB,
    new_labels JSONB,
    missing_labels JSONB,
    distribution_changes JSONB,
    alert_level VARCHAR(20),
    alerts JSONB
);

CREATE INDEX IF NOT EXISTS idx_cleansing_drift_project ON cleansing_drift_reports(project_id);
CREATE INDEX IF NOT EXISTS idx_cleansing_drift_alert ON cleansing_drift_reports(alert_level);

-- ========================================
-- 6. cleansing_mappings - マッピングテーブル
-- ========================================
CREATE TABLE IF NOT EXISTS cleansing_mappings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID REFERENCES cleansing_projects(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    column_name VARCHAR(255),
    mappings JSONB NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    is_active BOOLEAN DEFAULT true
);

CREATE INDEX IF NOT EXISTS idx_cleansing_mappings_project ON cleansing_mappings(project_id);
CREATE INDEX IF NOT EXISTS idx_cleansing_mappings_column ON cleansing_mappings(column_name);

-- ========================================
-- Helper function: apply_count をインクリメント
-- ========================================
CREATE OR REPLACE FUNCTION increment_recipe_apply_count(p_recipe_id UUID)
RETURNS INTEGER AS $$
DECLARE
    new_count INTEGER;
BEGIN
    UPDATE cleansing_recipes
    SET apply_count = apply_count + 1,
        last_applied_at = NOW()
    WHERE id = p_recipe_id
    RETURNING apply_count INTO new_count;

    RETURN new_count;
END;
$$ LANGUAGE plpgsql;

-- ========================================
-- Trigger: updated_at を自動更新
-- ========================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Projects
DROP TRIGGER IF EXISTS update_cleansing_projects_updated_at ON cleansing_projects;
CREATE TRIGGER update_cleansing_projects_updated_at
    BEFORE UPDATE ON cleansing_projects
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Recipes
DROP TRIGGER IF EXISTS update_cleansing_recipes_updated_at ON cleansing_recipes;
CREATE TRIGGER update_cleansing_recipes_updated_at
    BEFORE UPDATE ON cleansing_recipes
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Mappings
DROP TRIGGER IF EXISTS update_cleansing_mappings_updated_at ON cleansing_mappings;
CREATE TRIGGER update_cleansing_mappings_updated_at
    BEFORE UPDATE ON cleansing_mappings
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();
