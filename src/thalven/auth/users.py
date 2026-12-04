"""Persistent account store for department-scoped demo and local authentication."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
import uuid
from threading import RLock
from typing import Any

DEPARTMENTS = ("Engineering", "Finance", "Legal", "People", "Security")
_PBKDF2_ROUNDS = 310_000


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ROUNDS)
    return f"pbkdf2_sha256${_PBKDF2_ROUNDS}${salt.hex()}${derived.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, rounds_text, salt_hex, expected_hex = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(rounds_text))
        return hmac.compare_digest(actual.hex(), expected_hex)
    except (ValueError, TypeError):
        return False


class UserStore:
    """Reuse a bounded PostgreSQL connection pool or one locked SQLite connection."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self._lock = RLock()
        self._pool: Any | None = None
        self._sqlite: sqlite3.Connection | None = None
        if database_url.startswith(("postgresql://", "postgres://")):
            from psycopg_pool import ConnectionPool
            from psycopg.rows import dict_row

            self._pool = ConnectionPool(database_url, min_size=1, max_size=5,
                                        kwargs={"autocommit": True, "row_factory": dict_row})
            self._pool.wait()
        elif database_url.startswith("sqlite:///"):
            path = database_url.removeprefix("sqlite:///")
            if path != ":memory:":
                os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
            self._sqlite = sqlite3.connect(path, check_same_thread=False)
            self._sqlite.row_factory = sqlite3.Row
        else:
            raise ValueError("UserStore supports only PostgreSQL and SQLite URLs.")

    def initialize(self) -> None:
        if self._pool is not None:
            with self._pool.connection() as conn:
                conn.execute("""CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY, full_name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL, department TEXT NOT NULL CHECK(department IN
                    ('Engineering','Finance','Legal','People','Security')),
                    role TEXT NOT NULL DEFAULT 'employee' CHECK(role IN ('employee','manager','admin','auditor')),
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now())""")
                conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email)")
        else:
            assert self._sqlite is not None
            with self._lock, self._sqlite:
                self._sqlite.execute("""CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY, full_name TEXT NOT NULL, email TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    password_hash TEXT NOT NULL, department TEXT NOT NULL CHECK(department IN
                    ('Engineering','Finance','Legal','People','Security')),
                    role TEXT NOT NULL DEFAULT 'employee' CHECK(role IN ('employee','manager','admin','auditor')),
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
                self._sqlite.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email COLLATE NOCASE)")

    def create(self, full_name: str, email: str, password: str, department: str) -> dict[str, Any]:
        if department not in DEPARTMENTS:
            raise ValueError("Invalid department.")
        user = {
            "id": str(uuid.uuid4()), "full_name": full_name.strip(), "email": email.strip().casefold(),
            "password_hash": hash_password(password), "department": department, "role": "employee",
        }
        try:
            if self._pool is not None:
                with self._pool.connection() as conn:
                    conn.execute("INSERT INTO users(id,full_name,email,password_hash,department,role) VALUES(%s,%s,%s,%s,%s,%s)",
                                 tuple(user.values()))
            else:
                assert self._sqlite is not None
                with self._lock, self._sqlite:
                    self._sqlite.execute("INSERT INTO users(id,full_name,email,password_hash,department,role) VALUES(?,?,?,?,?,?)",
                                         tuple(user.values()))
        except Exception as exc:
            if "unique" in str(exc).casefold() or "duplicate key" in str(exc).casefold():
                raise ValueError("An account with that email already exists.") from exc
            raise
        return {key: value for key, value in user.items() if key != "password_hash"}

    def get_by_email(self, email: str) -> dict[str, Any] | None:
        if self._pool is not None:
            with self._pool.connection() as conn:
                row = conn.execute("SELECT * FROM users WHERE email=%s", (email.strip().casefold(),)).fetchone()
        else:
            assert self._sqlite is not None
            with self._lock:
                row = self._sqlite.execute("SELECT * FROM users WHERE email=?", (email.strip().casefold(),)).fetchone()
        return dict(row) if row else None

    def get_by_id(self, user_id: str) -> dict[str, Any] | None:
        if self._pool is not None:
            with self._pool.connection() as conn:
                row = conn.execute("SELECT id,full_name,email,department,role,created_at FROM users WHERE id=%s", (user_id,)).fetchone()
        else:
            assert self._sqlite is not None
            with self._lock:
                row = self._sqlite.execute("SELECT id,full_name,email,department,role,created_at FROM users WHERE id=?", (user_id,)).fetchone()
        return dict(row) if row else None

    def seed_demo_accounts(self) -> None:
        accounts = (
            ("Alex Engineering", "alex.eng@thalven.ai", "Engineering"),
            ("Sara Finance", "sara.fin@thalven.ai", "Finance"),
            ("Omar Legal", "omar.legal@thalven.ai", "Legal"),
            ("Maya People", "maya.people@thalven.ai", "People"),
            ("Zane Security", "zane.sec@thalven.ai", "Security"),
        )
        for full_name, email, department in accounts:
            if self.get_by_email(email) is None:
                try:
                    self.create(full_name, email, "Password123!", department)
                except ValueError:
                    pass

    def close(self) -> None:
        if self._pool is not None:
            self._pool.close()
        if self._sqlite is not None:
            self._sqlite.close()
