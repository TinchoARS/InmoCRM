from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import settings
from tests.conftest import ADMIN_PASSWORD, EMPLOYEE_PASSWORD


def _login(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_login_returns_token_and_user(anon_client, admin_user):
    response = _login(anon_client, "ADMIN@zorba.com", ADMIN_PASSWORD)
    assert response.status_code == 200
    data = response.json()
    assert data["user"] == {"id": admin_user.id, "email": "admin@zorba.com", "name": "Admin", "role": "admin"}
    assert data["expires_at"]

    me = anon_client.get("/api/auth/me", headers={"Authorization": f"Bearer {data['access_token']}"})
    assert me.status_code == 200
    assert me.json()["role"] == "admin"


def test_login_rejects_bad_credentials(anon_client, admin_user):
    assert _login(anon_client, "admin@zorba.com", "incorrecta").status_code == 401
    assert _login(anon_client, "nadie@zorba.com", ADMIN_PASSWORD).status_code == 401


def test_inactive_user_cannot_login_nor_use_token(employee_client, employee_user, db):
    # El token se emitió antes de desactivar la cuenta: tiene que dejar de servir.
    assert employee_client.get("/api/auth/me").status_code == 200
    employee_user.is_active = False
    db.commit()
    assert employee_client.get("/api/auth/me").status_code == 401
    assert _login(employee_client, "empleado@zorba.com", EMPLOYEE_PASSWORD).status_code == 401


def test_invalid_and_expired_tokens_are_rejected(anon_client, admin_user):
    assert anon_client.get("/api/dashboard", headers={"Authorization": "Bearer basura"}).status_code == 401

    expired = jwt.encode(
        {"sub": str(admin_user.id), "role": "admin", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        settings.secret_key,
        algorithm=settings.algorithm,
    )
    assert anon_client.get("/api/dashboard", headers={"Authorization": f"Bearer {expired}"}).status_code == 401

    forged = jwt.encode({"sub": str(admin_user.id), "exp": 9999999999}, "otra-clave-de-32-bytes-o-mas-para-hs256", algorithm="HS256")
    assert anon_client.get("/api/dashboard", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_protected_endpoints_require_auth(anon_client):
    for path in ("/api/dashboard", "/api/clients", "/api/properties", "/api/users", "/api/auth/me"):
        assert anon_client.get(path).status_code == 401, path


def test_admin_manages_users(client):
    created = client.post(
        "/api/users",
        json={"email": "Nuevo@Zorba.com", "name": "Nuevo", "password": "clave-segura-1", "role": "empleado"},
    )
    assert created.status_code == 201
    user = created.json()
    assert user["email"] == "nuevo@zorba.com"
    assert "hashed_password" not in user

    duplicate = client.post(
        "/api/users", json={"email": "nuevo@zorba.com", "name": "X", "password": "clave-segura-1"}
    )
    assert duplicate.status_code == 409

    assert client.post("/api/users", json={"email": "c@zorba.com", "name": "C", "password": "corta"}).status_code == 422

    updated = client.patch(f"/api/users/{user['id']}", json={"role": "admin", "password": "otra-clave-22"})
    assert updated.status_code == 200
    assert updated.json()["role"] == "admin"
    assert _login(client, "nuevo@zorba.com", "otra-clave-22").status_code == 200

    listing = client.get("/api/users")
    assert listing.status_code == 200
    assert {u["email"] for u in listing.json()} == {"admin@zorba.com", "nuevo@zorba.com"}


def test_admin_cannot_lock_themselves_out(client, admin_user):
    assert client.patch(f"/api/users/{admin_user.id}", json={"is_active": False}).status_code == 400
    assert client.patch(f"/api/users/{admin_user.id}", json={"role": "empleado"}).status_code == 400
    assert client.patch(f"/api/users/{admin_user.id}", json={"name": "Admin Zorba"}).status_code == 200


def test_employee_cannot_manage_users(employee_client):
    assert employee_client.get("/api/users").status_code == 403
    assert (
        employee_client.post(
            "/api/users", json={"email": "x@zorba.com", "name": "X", "password": "clave-segura-1"}
        ).status_code
        == 403
    )
    assert employee_client.get("/api/auth/me").json()["role"] == "empleado"
