"""Server-backed registration, login, cookie, and department-claim tests."""

from __future__ import annotations

from fastapi.testclient import TestClient
from pydantic import SecretStr

from thalven.auth.tokens import decode_access_token
from thalven.demo import create_demo_app
from thalven.settings import Settings


def _client(tmp_path):
    settings = Settings(app_env="test", database_url=f"sqlite:///{tmp_path / 'accounts.db'}",
                        jwt_secret_key=SecretStr("auth-test-signing-secret-0123456789"))
    return TestClient(create_demo_app(settings))


def test_signup_duplicate_invalid_department_me_and_logout(tmp_path) -> None:
    with _client(tmp_path) as client:
        assert client.get("/api/sources").status_code == 401
        assert client.get("/security", follow_redirects=False).status_code == 303
        response = client.post("/api/auth/signup", json={
            "full_name": "  Jamie   Engineer ", "email": "JAMIE@EXAMPLE.COM",
            "password": "a-strong-password", "department": "Engineering",
        })
        assert response.status_code == 201
        payload = response.json()
        assert payload["user"]["full_name"] == "Jamie Engineer"
        assert payload["user"]["role"] == "employee"
        cookie = response.headers["set-cookie"].lower()
        assert "httponly" in cookie and "samesite=lax" in cookie
        assert client.get("/api/auth/me").json()["allowed_handbook_scope"] == "Engineering"
        assert client.get("/workspace").status_code == 200
        sources = client.get("/api/sources").json()
        assert sources["accessible_departments"] == ["Engineering"]
        assert set(sources["blocked_departments"]) == {"Finance", "Legal", "People", "Security"}
        assert client.post("/api/auth/signup", json={
            "full_name": "Jamie Engineer", "email": "jamie@example.com",
            "password": "a-strong-password", "department": "Engineering",
        }).status_code == 409
        invalid = client.post("/api/auth/signup", json={
            "full_name": "No Access", "email": "no@example.com",
            "password": "a-strong-password", "department": "Unclassified",
        })
        assert invalid.status_code == 422
        assert client.post("/api/auth/logout").json() == {"ok": True}
        assert client.get("/api/auth/me").status_code == 401
        assert client.get("/workspace", follow_redirects=False).status_code == 303


def test_seeded_department_accounts_login_and_issue_signed_claims(tmp_path) -> None:
    with _client(tmp_path) as client:
        engineering = client.post("/api/auth/login", json={
            "email": "alex.eng@thalven.ai", "password": "Password123!",
        })
        finance = client.post("/api/auth/login", json={
            "email": "sara.fin@thalven.ai", "password": "Password123!",
        })
        assert engineering.status_code == finance.status_code == 200
        secret = "auth-test-signing-secret-0123456789"
        eng_identity = decode_access_token(engineering.json()["access_token"], secret)
        fin_identity = decode_access_token(finance.json()["access_token"], secret)
        assert (eng_identity.department, fin_identity.department) == ("Engineering", "Finance")
        assert eng_identity.user_id != fin_identity.user_id
        assert client.get("/api/auth/me").json()["department"] == "Finance"
        assert client.post("/api/auth/login", json={
            "email": "alex.eng@thalven.ai", "password": "wrong-password",
        }).status_code == 401


def test_cookie_secure_setting_applies_to_login_and_logout(tmp_path) -> None:
    settings = Settings(
        app_env="test", database_url=f"sqlite:///{tmp_path / 'secure-cookie.db'}",
        jwt_secret_key=SecretStr("secure-cookie-test-secret-0123456789"), cookie_secure=True,
    )
    with TestClient(create_demo_app(settings)) as client:
        login = client.post("/api/auth/login", json={
            "email": "alex.eng@thalven.ai", "password": "Password123!",
        })
        assert login.status_code == 200
        assert "secure" in login.headers["set-cookie"].casefold()
        logout = client.post("/api/auth/logout")
        assert "secure" in logout.headers["set-cookie"].casefold()
