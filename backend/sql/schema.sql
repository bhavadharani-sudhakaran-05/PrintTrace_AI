-- PrintTrace AI PostgreSQL Schema
-- Covers all 6 Modules: Batch Profiling, Defect Detection, Root Cause Investigation,
-- Corrective Actions, Historical Defect Intelligence, and Quality Dashboard.

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(160) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL DEFAULT '',
    auth_provider VARCHAR(30) DEFAULT 'local',
    email_verified BOOLEAN NOT NULL DEFAULT FALSE,
    verification_code VARCHAR(12),
    verification_expires_at TIMESTAMP WITH TIME ZONE,
    avatar_url TEXT DEFAULT '',
    role VARCHAR(60) DEFAULT 'Quality Engineer',
    plant_name VARCHAR(120) DEFAULT 'Tiruppur Textile Unit A',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS production_batches (
    id SERIAL PRIMARY KEY,
    batch_code VARCHAR(32) UNIQUE NOT NULL,
    operator_name VARCHAR(100) NOT NULL DEFAULT 'Bhavadharani',
    ink_type VARCHAR(80) NOT NULL,
    ink_viscosity VARCHAR(40) DEFAULT 'Medium (450 cP)',
    fabric_type VARCHAR(80) NOT NULL,
    fabric_gsm INTEGER DEFAULT 180,
    temperature_c NUMERIC(5, 1) NOT NULL,
    curing_time_sec INTEGER NOT NULL,
    printing_pressure_bar NUMERIC(4, 2) NOT NULL,
    mesh_count INTEGER DEFAULT 120,
    ambient_humidity_pct INTEGER DEFAULT 55,
    print_speed_m_min NUMERIC(4, 1) DEFAULT 12.0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS defect_inspections (
    id SERIAL PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES production_batches(id) ON DELETE CASCADE,
    image_path TEXT NOT NULL,
    defect_detected BOOLEAN NOT NULL DEFAULT TRUE,
    defect_type VARCHAR(60) NOT NULL, -- Cracking, Bleeding, Fading, Pinholes, Uneven Coverage, No Defect
    confidence_pct NUMERIC(5, 2) NOT NULL,
    severity VARCHAR(20) NOT NULL, -- Low, Medium, High, Critical
    bbox_x NUMERIC(5, 2),
    bbox_y NUMERIC(5, 2),
    bbox_w NUMERIC(5, 2),
    bbox_h NUMERIC(5, 2),
    cv_metrics JSONB DEFAULT '{}'::jsonb,
    possible_root_causes JSONB NOT NULL DEFAULT '[]'::jsonb,
    root_cause_factors JSONB NOT NULL DEFAULT '[]'::jsonb,
    suggested_actions JSONB NOT NULL DEFAULT '[]'::jsonb,
    primary_action TEXT NOT NULL,
    status VARCHAR(30) DEFAULT 'Open', -- Open, Investigating, Resolved
    engineer_notes TEXT DEFAULT '',
    analyzed_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS activity_logs (
    id SERIAL PRIMARY KEY,
    inspection_id INTEGER REFERENCES defect_inspections(id) ON DELETE SET NULL,
    event_type VARCHAR(40) NOT NULL, -- analysis, root_cause, corrective_action, resolved
    message TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS system_settings (
    key VARCHAR(80) PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_inspections_defect_type ON defect_inspections(defect_type);
CREATE INDEX IF NOT EXISTS idx_inspections_analyzed_at ON defect_inspections(analyzed_at DESC);
CREATE INDEX IF NOT EXISTS idx_batches_ink_fabric ON production_batches(ink_type, fabric_type);
