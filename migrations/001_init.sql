-- PostgreSQL 16 + pgvector schema. Run as a database administrator.
CREATE EXTENSION IF NOT EXISTS vector;

DO $$ BEGIN
    CREATE ROLE thalvin_app NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN
    CREATE ROLE thalvin_readonly NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
EXCEPTION WHEN duplicate_object THEN NULL; END $$;
ALTER ROLE thalvin_app NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
ALTER ROLE thalvin_readonly NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;

CREATE TABLE IF NOT EXISTS tenants (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL REFERENCES tenants(id),
    title TEXT NOT NULL,
    source_type TEXT NOT NULL,
    department TEXT NOT NULL DEFAULT 'Unclassified' CHECK (department IN ('Engineering','Finance','Legal','People','Security','Unclassified')),
    classification TEXT NOT NULL CHECK (classification IN ('public','internal','confidential','restricted')),
    allowed_roles TEXT[] NOT NULL,
    content_hash TEXT NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_by TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, department, content_hash)
);
CREATE TABLE IF NOT EXISTS document_chunks (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    tenant_id TEXT NOT NULL REFERENCES tenants(id),
    department TEXT NOT NULL DEFAULT 'Unclassified' CHECK (department IN ('Engineering','Finance','Legal','People','Security','Unclassified')),
    chunk_index INT NOT NULL CHECK (chunk_index >= 0),
    section_heading TEXT NOT NULL DEFAULT '',
    page_number INT NOT NULL DEFAULT 1 CHECK (page_number >= 1),
    content TEXT NOT NULL,
    classification TEXT NOT NULL CHECK (classification IN ('public','internal','confidential','restricted')),
    allowed_roles TEXT[] NOT NULL,
    embedding VECTOR(768),
    search_tsv TSVECTOR GENERATED ALWAYS AS (to_tsvector('english', coalesce(section_heading,'') || ' ' || content)) STORED,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (document_id, chunk_index)
);
CREATE TABLE IF NOT EXISTS audit_logs (
    id BIGSERIAL PRIMARY KEY,
    trace_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL REFERENCES tenants(id),
    user_id TEXT NOT NULL,
    role TEXT NOT NULL,
    department TEXT NOT NULL DEFAULT 'Unclassified',
    channel TEXT NOT NULL,
    action TEXT NOT NULL,
    guardrail_layer TEXT NOT NULL,
    decision TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_documents_tenant ON documents(tenant_id);
CREATE INDEX IF NOT EXISTS idx_chunks_tenant ON document_chunks(tenant_id);
CREATE INDEX IF NOT EXISTS idx_documents_department ON documents(tenant_id, department);
CREATE INDEX IF NOT EXISTS idx_chunks_department ON document_chunks(tenant_id, department);
CREATE INDEX IF NOT EXISTS idx_chunks_fts ON document_chunks USING GIN(search_tsv);
CREATE INDEX IF NOT EXISTS idx_chunks_embedding ON document_chunks USING hnsw(embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS idx_audit_tenant_created ON audit_logs(tenant_id, created_at DESC);

ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenants FORCE ROW LEVEL SECURITY;
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;
ALTER TABLE document_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE document_chunks FORCE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS tenant_self_access ON tenants;
CREATE POLICY tenant_self_access ON tenants FOR SELECT
    USING (id = current_setting('app.current_tenant_id', true));
DROP POLICY IF EXISTS tenant_self_insert ON tenants;
CREATE POLICY tenant_self_insert ON tenants FOR INSERT
    WITH CHECK (id = current_setting('app.current_tenant_id', true));

DROP POLICY IF EXISTS tenant_document_access ON documents;
CREATE POLICY tenant_document_access ON documents FOR ALL
    USING (
        tenant_id = current_setting('app.current_tenant_id', true)
        AND lower(trim(department)) = lower(trim(current_setting('app.current_department', true)))
        AND current_setting('app.current_role', true) = ANY(allowed_roles)
        AND CASE current_setting('app.current_role', true)
            WHEN 'employee' THEN classification IN ('public','internal')
            WHEN 'manager' THEN classification IN ('public','internal','confidential')
            WHEN 'admin' THEN classification IN ('public','internal','confidential','restricted')
            WHEN 'auditor' THEN classification IN ('public','internal')
            ELSE false END
    )
    WITH CHECK (
        tenant_id = current_setting('app.current_tenant_id', true)
        AND lower(trim(department)) = lower(trim(current_setting('app.current_department', true)))
        AND current_setting('app.current_role', true) = ANY(allowed_roles)
        AND CASE current_setting('app.current_role', true)
            WHEN 'employee' THEN classification IN ('public','internal')
            WHEN 'manager' THEN classification IN ('public','internal','confidential')
            WHEN 'admin' THEN classification IN ('public','internal','confidential','restricted')
            WHEN 'auditor' THEN classification IN ('public','internal')
            ELSE false END
    );

DROP POLICY IF EXISTS tenant_chunk_access ON document_chunks;
CREATE POLICY tenant_chunk_access ON document_chunks FOR ALL
    USING (
        tenant_id = current_setting('app.current_tenant_id', true)
        AND lower(trim(department)) = lower(trim(current_setting('app.current_department', true)))
        AND current_setting('app.current_role', true) = ANY(allowed_roles)
        AND CASE current_setting('app.current_role', true)
            WHEN 'employee' THEN classification IN ('public','internal')
            WHEN 'manager' THEN classification IN ('public','internal','confidential')
            WHEN 'admin' THEN classification IN ('public','internal','confidential','restricted')
            WHEN 'auditor' THEN classification IN ('public','internal')
            ELSE false END
        AND EXISTS (SELECT 1 FROM documents d
                    WHERE d.id=document_chunks.document_id AND d.tenant_id=document_chunks.tenant_id
                      AND lower(trim(d.department))=lower(trim(document_chunks.department)))
    )
    WITH CHECK (
        tenant_id = current_setting('app.current_tenant_id', true)
        AND lower(trim(department)) = lower(trim(current_setting('app.current_department', true)))
        AND current_setting('app.current_role', true) = ANY(allowed_roles)
        AND CASE current_setting('app.current_role', true)
            WHEN 'employee' THEN classification IN ('public','internal')
            WHEN 'manager' THEN classification IN ('public','internal','confidential')
            WHEN 'admin' THEN classification IN ('public','internal','confidential','restricted')
            WHEN 'auditor' THEN classification IN ('public','internal')
            ELSE false END
        AND EXISTS (SELECT 1 FROM documents d
                    WHERE d.id=document_chunks.document_id AND d.tenant_id=document_chunks.tenant_id
                      AND lower(trim(d.department))=lower(trim(document_chunks.department)))
    );

DROP POLICY IF EXISTS tenant_audit_access ON audit_logs;
DROP POLICY IF EXISTS tenant_audit_read ON audit_logs;
DROP POLICY IF EXISTS tenant_audit_insert ON audit_logs;
CREATE POLICY tenant_audit_read ON audit_logs FOR SELECT
    USING (
        tenant_id = current_setting('app.current_tenant_id', true)
        AND lower(trim(department)) = lower(trim(current_setting('app.current_department', true)))
        AND current_setting('app.current_role', true) IN ('admin','auditor')
    );
DROP POLICY IF EXISTS tenant_guardrail_event_read ON audit_logs;
CREATE POLICY tenant_guardrail_event_read ON audit_logs FOR SELECT
    USING (
        tenant_id = current_setting('app.current_tenant_id', true)
        AND lower(trim(department)) = lower(trim(current_setting('app.current_department', true)))
        AND action = 'guardrail_event'
    );
CREATE POLICY tenant_audit_insert ON audit_logs FOR INSERT
    WITH CHECK (
        tenant_id = current_setting('app.current_tenant_id', true)
        AND lower(trim(department)) = lower(trim(current_setting('app.current_department', true)))
        AND user_id = current_setting('app.current_user_id', true)
        AND role = current_setting('app.current_role', true)
    );

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    full_name TEXT NOT NULL CHECK (char_length(full_name) BETWEEN 1 AND 120),
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    department TEXT NOT NULL CHECK (department IN ('Engineering','Finance','Legal','People','Security')),
    role TEXT NOT NULL DEFAULT 'employee' CHECK (role IN ('employee','manager','admin','auditor')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email);

CREATE TABLE IF NOT EXISTS thalven_metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

GRANT USAGE ON SCHEMA public TO thalvin_app, thalvin_readonly;
GRANT SELECT, INSERT, UPDATE, DELETE ON tenants, documents, document_chunks, audit_logs TO thalvin_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON users TO thalvin_app;
GRANT SELECT, INSERT, UPDATE ON thalven_metadata TO thalvin_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO thalvin_app;
GRANT SELECT ON documents, document_chunks TO thalvin_readonly;
GRANT SELECT ON documents, document_chunks TO thalvin_app;
GRANT SELECT ON tenants, audit_logs TO thalvin_readonly;
