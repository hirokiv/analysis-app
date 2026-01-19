-- Ratebook Optimization Tables
-- レートブック最適化のためのテーブル

-- レートブックテーブル
CREATE TABLE IF NOT EXISTS ratebooks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    version INTEGER DEFAULT 1,
    base_price NUMERIC NOT NULL DEFAULT 10000,
    factors JSONB NOT NULL DEFAULT '[]'::jsonb,
    rates JSONB NOT NULL DEFAULT '{}'::jsonb,
    description TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 最適化履歴テーブル
CREATE TABLE IF NOT EXISTS optimization_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ratebook_id UUID REFERENCES ratebooks(id) ON DELETE CASCADE,
    session_id TEXT,  -- user_sessions.session_id を参照
    constraints JSONB,  -- 最適化制約条件
    initial_rates JSONB,  -- 最適化前のレート
    optimized_rates JSONB,  -- 最適化後のレート
    initial_margin NUMERIC,
    optimized_margin NUMERIC,
    margin_improvement_pct NUMERIC,
    initial_volume NUMERIC,
    optimized_volume NUMERIC,
    iterations INTEGER,
    success BOOLEAN DEFAULT false,
    message TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- インデックス
CREATE INDEX IF NOT EXISTS idx_ratebooks_name ON ratebooks(name);
CREATE INDEX IF NOT EXISTS idx_ratebooks_created_at ON ratebooks(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_optimization_runs_ratebook_id ON optimization_runs(ratebook_id);
CREATE INDEX IF NOT EXISTS idx_optimization_runs_created_at ON optimization_runs(created_at DESC);

-- 更新日時の自動更新トリガー
CREATE OR REPLACE FUNCTION update_ratebook_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trigger_ratebooks_updated_at ON ratebooks;
CREATE TRIGGER trigger_ratebooks_updated_at
    BEFORE UPDATE ON ratebooks
    FOR EACH ROW
    EXECUTE FUNCTION update_ratebook_updated_at();

-- コメント
COMMENT ON TABLE ratebooks IS 'レートブック（料率表）の定義';
COMMENT ON COLUMN ratebooks.factors IS '因子定義（JSON配列）: [{name, categories, rates}, ...]';
COMMENT ON COLUMN ratebooks.rates IS 'フラット化されたレート係数（キャッシュ用）';

COMMENT ON TABLE optimization_runs IS 'レートブック最適化の実行履歴';
COMMENT ON COLUMN optimization_runs.constraints IS '最適化制約条件: {rate_change_limit, price_change_limit, volume_target}';
