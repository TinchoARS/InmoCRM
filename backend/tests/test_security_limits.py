"""Controles agregados tras la revisión cruzada de la semana 3."""

from io import BytesIO

import pytest
from PIL import Image
from pydantic import ValidationError

from app.core.config import Settings
from app.models.property import Property
from app.services import images as images_service
from tests.conftest import EMPLOYEE_PASSWORD


def _jpeg(size=(64, 48)) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", size, (120, 80, 40)).save(buffer, format="JPEG")
    return buffer.getvalue()


def _new_property(client) -> int:
    response = client.post(
        "/api/properties",
        json={"address": "Calle 1", "operation_type": "venta", "property_type": "casa"},
    )
    assert response.status_code == 201
    return response.json()["id"]


@pytest.mark.parametrize("secret", ["", "change-me", "corta"])
def test_settings_reject_placeholder_secret_keys(secret):
    with pytest.raises(ValidationError):
        Settings(secret_key=secret, _env_file=None)


def test_password_reset_closes_existing_sessions(client, employee_client, employee_user):
    assert employee_client.get("/api/auth/me").status_code == 200

    response = client.patch(f"/api/users/{employee_user.id}", json={"password": "clave-nueva-123"})
    assert response.status_code == 200

    assert employee_client.get("/api/auth/me").status_code == 401
    old_login = employee_client.post(
        "/api/auth/login", json={"email": "empleado@zorba.com", "password": EMPLOYEE_PASSWORD}
    )
    assert old_login.status_code == 401
    new_login = employee_client.post(
        "/api/auth/login", json={"email": "empleado@zorba.com", "password": "clave-nueva-123"}
    )
    assert new_login.status_code == 200
    token = new_login.json()["access_token"]
    assert employee_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200


def test_role_change_applies_immediately(client, employee_client, employee_user):
    assert employee_client.get("/api/users").status_code == 403
    assert client.patch(f"/api/users/{employee_user.id}", json={"role": "admin"}).status_code == 200
    # El backend lee el rol de la base en cada request, no del token.
    assert employee_client.get("/api/users").status_code == 200


def test_whitespace_only_names_are_rejected(client, employee_user):
    created = client.post(
        "/api/users", json={"email": "x@zorba.com", "name": "   ", "password": "clave-segura-1"}
    )
    assert created.status_code == 422
    updated = client.patch(f"/api/users/{employee_user.id}", json={"name": "  "})
    assert updated.status_code == 422
    trimmed = client.patch(f"/api/users/{employee_user.id}", json={"name": "  Lucía  "})
    assert trimmed.json()["name"] == "Lucía"


def test_oversized_request_is_rejected_before_reading_the_body(client):
    property_id = _new_property(client)
    response = client.post(
        f"/api/properties/{property_id}/images",
        content=b"x",
        headers={"Content-Type": "multipart/form-data; boundary=x", "Content-Length": str(200 * 1024 * 1024)},
    )
    assert response.status_code == 413


def test_multipart_without_valid_token_is_rejected_before_parsing(anon_client, client):
    property_id = _new_property(client)
    files = {"files": ("foto.jpg", _jpeg(), "image/jpeg")}
    response = anon_client.post(f"/api/properties/{property_id}/images", files=files, headers={"Authorization": ""})
    assert response.status_code == 401
    forged = anon_client.post(
        f"/api/properties/{property_id}/images", files=files, headers={"Authorization": "Bearer basura"}
    )
    assert forged.status_code == 401


def test_streamed_body_over_the_limit_is_cut(client, monkeypatch):
    property_id = _new_property(client)
    # El middleware se configura al arrancar; se achica el tope del que ya está montado.
    middleware = client.app.middleware_stack
    while middleware is not None and type(middleware).__name__ != "RequestLimitsMiddleware":
        middleware = getattr(middleware, "app", None)
    assert middleware is not None
    monkeypatch.setattr(middleware, "max_body_bytes", 1024)

    def chunks():
        for _ in range(8):
            yield b"x" * 512

    response = client.post(
        f"/api/properties/{property_id}/images",
        content=chunks(),
        headers={"Content-Type": "multipart/form-data; boundary=x"},
    )
    assert response.status_code == 413


def test_pixel_limit_is_enforced_before_decoding(client, monkeypatch):
    property_id = _new_property(client)
    monkeypatch.setattr(images_service, "MAX_PIXELS", 1000)
    response = client.post(
        f"/api/properties/{property_id}/images", files={"files": ("grande.jpg", _jpeg((64, 48)), "image/jpeg")}
    )
    assert response.status_code == 400
    assert "píxeles" in response.json()["detail"]


def test_rows_saved_under_older_rules_stay_readable(client, db):
    db.add(
        Property(
            address="Calle 2",
            city="Buenos Aires",
            operation_type="venta",
            property_type="casa",
            status="disponible",
            currency="USD",
            bedrooms=250,
            description="x" * 20_000,
        )
    )
    db.commit()
    listing = client.get("/api/properties")
    assert listing.status_code == 200
    item = listing.json()["items"][0]
    assert item["bedrooms"] == 250
    assert client.get(f"/api/properties/{item['id']}").status_code == 200
