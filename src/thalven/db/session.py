"""Transaction-scoped PostgreSQL tenant and role context."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

from psycopg import sql

from thalven.auth.tokens import Identity


@contextmanager
def tenant_transaction(conn: Any, identity: Identity, *, readonly: bool = False) -> Iterator[Any]:
    """Set RLS claims transaction-locally; never retain identity on a pooled connection."""
    with conn.transaction():
        with conn.cursor() as cur:
            if readonly:
                cur.execute("SET TRANSACTION READ ONLY")
            cur.execute(sql.SQL("SET LOCAL ROLE {}").format(
                sql.Identifier("thalvin_readonly" if readonly else "thalvin_app")
            ))
            cur.execute("SELECT set_config('app.current_tenant_id', %s, true)", (identity.tenant_id,))
            cur.execute("SELECT set_config('app.current_role', %s, true)", (identity.role,))
            cur.execute("SELECT set_config('app.current_user_id', %s, true)", (identity.user_id,))
            cur.execute(sql.SQL("SET LOCAL app.current_department = {}").format(sql.Literal(identity.department)))
        yield conn
