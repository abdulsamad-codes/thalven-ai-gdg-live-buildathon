"""Tenant-isolated PostgreSQL + pgvector query helpers with transaction-scoped SET LOCAL."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence


@dataclass(frozen=True)
class TenantScope:
    """Verified caller scope bound to each database transaction via SET LOCAL."""

    tenant_id: str
    user_id: str
    clearance_level: int = 1
    user_role: str = "employee"


def apply_rls_scope_sync(conn: Any, scope: TenantScope) -> None:
    """Set transaction-scoped RLS variables inside an active SQL transaction."""
    with conn.cursor() as cur:
        cur.execute("SELECT set_config('app.current_tenant_id', %s, true)", (scope.tenant_id,))
        cur.execute("SELECT set_config('app.current_user_id', %s, true)", (scope.user_id,))
        cur.execute("SELECT set_config('app.user_clearance', %s, true)", (str(scope.clearance_level),))
        cur.execute("SELECT set_config('app.user_role', %s, true)", (scope.user_role,))


async def apply_rls_scope_async(conn: Any, scope: TenantScope) -> None:
    """Async variant setting transaction-scoped RLS variables inside an active transaction."""
    async with conn.cursor() as cur:
        await cur.execute("SELECT set_config('app.current_tenant_id', %s, true)", (scope.tenant_id,))
        await cur.execute("SELECT set_config('app.current_user_id', %s, true)", (scope.user_id,))
        await cur.execute("SELECT set_config('app.user_clearance', %s, true)", (str(scope.clearance_level),))
        await cur.execute("SELECT set_config('app.user_role', %s, true)", (scope.user_role,))


def reciprocal_rank_fusion(
    vector_ranked_ids: Sequence[int],
    lexical_ranked_ids: Sequence[int],
    k: int = 60,
) -> list[tuple[int, float]]:
    """Compute Reciprocal Rank Fusion (RRF) scores combining dense vector and tsvector ranks."""
    scores: dict[int, float] = {}
    for rank, doc_id in enumerate(vector_ranked_ids, start=1):
        scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
    for rank, doc_id in enumerate(lexical_ranked_ids, start=1):
        scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda item: item[1], reverse=True)
