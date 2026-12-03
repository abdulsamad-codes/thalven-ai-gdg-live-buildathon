---
trigger: always_on
---
# PostgreSQL & MCP Data Plane Rules for Thalven AI

1. Every RAG chunk table, prompt log, and metadata table must enable and force Row-Level Security (`ENABLE ROW LEVEL SECURITY` and `FORCE ROW LEVEL SECURITY`).
2. Every database query in the MCP handler must run inside an explicit transaction block that executes `SET LOCAL app.current_tenant_id` and `SET LOCAL app.user_clearance` before querying.
3. All MCP database tools in `tools.yaml` must be fixed-statement, parameterized `SELECT` queries over a read-only database role.
4. Hybrid retrieval pairs two-stage MRL `pgvector` search (768-d Stage 1 recall -> 3,072-d Stage 2 re-rank) with native PostgreSQL `tsvector` full-text search under the same RLS policy boundary.
