-- User accounts are trusted identity sources; RLS on handbook rows enforces their signed scope.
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
GRANT SELECT, INSERT, UPDATE, DELETE ON users TO thalven_app;
