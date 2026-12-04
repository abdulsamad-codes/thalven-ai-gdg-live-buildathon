-- Thalven AI PostgreSQL + pgvector Schema with Native Row-Level Security (RLS)
-- Enforces tenant isolation and clearance levels via transaction-scoped SET LOCAL variables.

CREATE EXTENSION IF NOT EXISTS vector;

DO $$ BEGIN
    CREATE ROLE thalven_app NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN
    CREATE ROLE thalven_readonly NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
EXCEPTION WHEN duplicate_object THEN NULL; END $$;
ALTER ROLE thalven_app NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
ALTER ROLE thalven_readonly NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;

CREATE TABLE IF NOT EXISTS enterprise_documents (
    id BIGSERIAL PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    owner_user_id TEXT NOT NULL,
    clearance_level INT NOT NULL DEFAULT 1,
    title TEXT NOT NULL,
    source_uri TEXT NOT NULL,
    chunk_index INT NOT NULL DEFAULT 0,
    content TEXT NOT NULL,
    content_tsv TSVECTOR GENERATED ALWAYS AS (to_tsvector('english', coalesce(title, '') || ' ' || content)) STORED,
    embedding_768 VECTOR(768) NOT NULL,
    embedding_3072 VECTOR(3072) NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_enterprise_docs_tsv ON enterprise_documents USING GIN (content_tsv);
CREATE INDEX IF NOT EXISTS idx_enterprise_docs_mrl_768 ON enterprise_documents USING hnsw (embedding_768 vector_cosine_ops);
CREATE INDEX IF NOT EXISTS idx_enterprise_docs_tenant ON enterprise_documents (tenant_id, clearance_level);

CREATE TABLE IF NOT EXISTS customer_records (
    id BIGSERIAL PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    owner_user_id TEXT NOT NULL,
    clearance_level INT NOT NULL DEFAULT 1,
    summary TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_prompt_logs (
    id BIGSERIAL PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    trace_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Restricted internal table that standard users and support roles must NEVER access
CREATE TABLE IF NOT EXISTS restricted_fraud_rules (
    id BIGSERIAL PRIMARY KEY,
    rule_name TEXT NOT NULL,
    rule_expression TEXT NOT NULL
);

-- Enable & Force Row-Level Security on all tenant-scoped tables
ALTER TABLE enterprise_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE enterprise_documents FORCE ROW LEVEL SECURITY;

ALTER TABLE customer_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE customer_records FORCE ROW LEVEL SECURITY;

ALTER TABLE audit_prompt_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_prompt_logs FORCE ROW LEVEL SECURITY;

ALTER TABLE restricted_fraud_rules ENABLE ROW LEVEL SECURITY;
ALTER TABLE restricted_fraud_rules FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS tenant_document_isolation ON enterprise_documents;
CREATE POLICY tenant_document_isolation ON enterprise_documents
    USING (
        tenant_id = current_setting('app.current_tenant', true)
        AND clearance_level <= COALESCE(NULLIF(current_setting('app.user_clearance', true), ''), '0')::int
    );

DROP POLICY IF EXISTS tenant_customer_isolation ON customer_records;
CREATE POLICY tenant_customer_isolation ON customer_records
    USING (
        tenant_id = current_setting('app.current_tenant', true)
        AND clearance_level <= COALESCE(NULLIF(current_setting('app.user_clearance', true), ''), '0')::int
        AND (
            current_setting('app.user_role', true) IN ('support', 'auditor', 'admin')
            OR owner_user_id = current_setting('app.current_user_id', true)
        )
    );

DROP POLICY IF EXISTS tenant_audit_isolation ON audit_prompt_logs;
CREATE POLICY tenant_audit_isolation ON audit_prompt_logs
    USING (
        tenant_id = current_setting('app.current_tenant', true)
        AND user_id = current_setting('app.current_user_id', true)
    );

-- Read-only role for MCP Toolbox (never granted access to restricted_fraud_rules)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'thalven_readonly') THEN
        CREATE ROLE thalven_readonly NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
    END IF;
END $$;
ALTER ROLE thalven_readonly NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;

REVOKE ALL ON ALL TABLES IN SCHEMA public FROM thalven_readonly;
GRANT SELECT ON enterprise_documents, customer_records TO thalven_readonly;
