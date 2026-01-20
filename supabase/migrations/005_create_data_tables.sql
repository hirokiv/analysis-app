-- Migration: 005_create_data_tables.sql
-- Description: Create tables for centralized data management (v2: Storage-based)
-- Note: Uses 'stored_' prefix to avoid conflicts with existing tables

-- ============================================
-- stored_datasets: データセット管理（Storage連携）
-- ============================================
CREATE TABLE IF NOT EXISTS stored_datasets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    description TEXT,
    source_module TEXT NOT NULL CHECK (source_module IN ('cleansing', 'model_learning', 'ratebook', 'upload')),
    row_count INTEGER,
    column_names JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    created_by TEXT
);

CREATE INDEX IF NOT EXISTS idx_stored_datasets_source_module ON stored_datasets(source_module);
CREATE INDEX IF NOT EXISTS idx_stored_datasets_created_at ON stored_datasets(created_at DESC);

COMMENT ON TABLE stored_datasets IS 'データセットのメタデータ管理（実データはStorageに保存）';
COMMENT ON COLUMN stored_datasets.source_module IS '作成元モジュール: cleansing, model_learning, ratebook, upload';

-- ============================================
-- stored_dataset_files: データセットファイル参照
-- ============================================
CREATE TABLE IF NOT EXISTS stored_dataset_files (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id UUID NOT NULL REFERENCES stored_datasets(id) ON DELETE CASCADE,
    storage_path TEXT NOT NULL,
    file_type TEXT DEFAULT 'parquet' CHECK (file_type IN ('parquet', 'csv')),
    size_bytes BIGINT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_stored_dataset_files_dataset_id ON stored_dataset_files(dataset_id);

COMMENT ON TABLE stored_dataset_files IS 'データセットのStorageファイル参照';

-- ============================================
-- stored_models: 機械学習モデル管理（Storage連携）
-- ============================================
CREATE TABLE IF NOT EXISTS stored_models (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    model_type TEXT NOT NULL,
    task_type TEXT NOT NULL CHECK (task_type IN ('regression', 'classification')),
    features JSONB,
    target_column TEXT,
    metrics JSONB,
    hyperparameters JSONB,
    dataset_id UUID REFERENCES stored_datasets(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    created_by TEXT
);

CREATE INDEX IF NOT EXISTS idx_stored_models_model_type ON stored_models(model_type);
CREATE INDEX IF NOT EXISTS idx_stored_models_task_type ON stored_models(task_type);
CREATE INDEX IF NOT EXISTS idx_stored_models_created_at ON stored_models(created_at DESC);

COMMENT ON TABLE stored_models IS '学習済みモデルのメタデータ管理（バイナリはStorageに保存）';
COMMENT ON COLUMN stored_models.model_type IS 'linear_regression, logistic_regression, lightgbm_regressor, lightgbm_classifier など';

-- ============================================
-- stored_model_files: モデルファイル参照
-- ============================================
CREATE TABLE IF NOT EXISTS stored_model_files (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    model_id UUID NOT NULL REFERENCES stored_models(id) ON DELETE CASCADE,
    storage_path TEXT NOT NULL,
    format TEXT DEFAULT 'joblib' CHECK (format IN ('joblib', 'pickle', 'onnx')),
    size_bytes BIGINT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_stored_model_files_model_id ON stored_model_files(model_id);

COMMENT ON TABLE stored_model_files IS 'モデルのStorageファイル参照';

-- ============================================
-- stored_optimization_results: 最適化結果
-- ============================================
CREATE TABLE IF NOT EXISTS stored_optimization_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT,
    model_id UUID REFERENCES stored_models(id) ON DELETE SET NULL,
    optimizer_type TEXT DEFAULT 'v2',
    config JSONB,
    initial_rates JSONB,
    optimized_rates JSONB,
    metrics JSONB,
    debug_info JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    created_by TEXT
);

CREATE INDEX IF NOT EXISTS idx_stored_optimization_results_model_id ON stored_optimization_results(model_id);
CREATE INDEX IF NOT EXISTS idx_stored_optimization_results_created_at ON stored_optimization_results(created_at DESC);

COMMENT ON TABLE stored_optimization_results IS '料率最適化の実行結果';

-- ============================================
-- Row Level Security (RLS)
-- ============================================
ALTER TABLE stored_datasets ENABLE ROW LEVEL SECURITY;
ALTER TABLE stored_dataset_files ENABLE ROW LEVEL SECURITY;
ALTER TABLE stored_models ENABLE ROW LEVEL SECURITY;
ALTER TABLE stored_model_files ENABLE ROW LEVEL SECURITY;
ALTER TABLE stored_optimization_results ENABLE ROW LEVEL SECURITY;

-- Service key用ポリシー（全アクセス許可）
DO $$
BEGIN
    -- stored_datasets
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename = 'stored_datasets' AND policyname = 'Service key full access on stored_datasets') THEN
        CREATE POLICY "Service key full access on stored_datasets" ON stored_datasets FOR ALL USING (true);
    END IF;

    -- stored_dataset_files
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename = 'stored_dataset_files' AND policyname = 'Service key full access on stored_dataset_files') THEN
        CREATE POLICY "Service key full access on stored_dataset_files" ON stored_dataset_files FOR ALL USING (true);
    END IF;

    -- stored_models
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename = 'stored_models' AND policyname = 'Service key full access on stored_models') THEN
        CREATE POLICY "Service key full access on stored_models" ON stored_models FOR ALL USING (true);
    END IF;

    -- stored_model_files
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename = 'stored_model_files' AND policyname = 'Service key full access on stored_model_files') THEN
        CREATE POLICY "Service key full access on stored_model_files" ON stored_model_files FOR ALL USING (true);
    END IF;

    -- stored_optimization_results
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename = 'stored_optimization_results' AND policyname = 'Service key full access on stored_optimization_results') THEN
        CREATE POLICY "Service key full access on stored_optimization_results" ON stored_optimization_results FOR ALL USING (true);
    END IF;
END $$;
