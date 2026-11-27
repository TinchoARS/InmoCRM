"""Ajustes pedidos en la revisión de la semana 3."""

from tests.conftest import EMPLOYEE_PASSWORD


def _create(client, **overrides):
    payload = {
        "address": "Calle 1",
        "operation_type": "venta",
        "property_type": "departamento",
        **overrides,
    }
    response = client.post("/api/properties", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def test_property_records_who_created_it(client, employee_client, admin_user, employee_user):
    by_admin = _create(client)
    by_employee = _create(employee_client, address="Calle 2")
    assert by_admin["created_by"] == {"id": admin_user.id, "name": admin_user.name}
    assert by_employee["created_by"] == {"id": employee_user.id, "name": employee_user.name}
    assert "title" not in by_admin

    listing = client.get("/api/properties", params={"created_by": employee_user.id}).json()
    assert [item["address"] for item in listing["items"]] == ["Calle 2"]


def test_title_is_no_longer_required(client):
    created = _create(client)
    assert client.get(f"/api/properties/{created['id']}").status_code == 200


def test_status_must_match_operation(client):
    rejected = client.post(
        "/api/properties",
        json={"address": "Calle 1", "operation_type": "venta", "property_type": "casa", "status": "alquilada"},
    )
    assert rejected.status_code == 422
    assert rejected.json()["detail"][0]["loc"][-1] == "status"

    rental = _create(client, operation_type="alquiler", status="alquilada")
    assert rental["status"] == "alquilada"

    # Cambiar solo la operación también se valida contra el estado actual.
    response = client.patch(f"/api/properties/{rental['id']}", json={"operation_type": "venta"})
    assert response.status_code == 422
    ok = client.patch(f"/api/properties/{rental['id']}", json={"operation_type": "venta", "status": "vendida"})
    assert ok.status_code == 200


def test_numeric_filters(client):
    _create(client, address="Chico", bedrooms=1, bathrooms=1, area_m2=40)
    _create(client, address="Mediano", bedrooms=2, bathrooms=1, area_m2=70)
    _create(client, address="Grande", bedrooms=4, bathrooms=3, area_m2=180)
    _create(client, address="Sin datos")

    def addresses(**params):
        return sorted(item["address"] for item in client.get("/api/properties", params=params).json()["items"])

    assert addresses(bedrooms_min=2) == ["Grande", "Mediano"]
    assert addresses(bathrooms_min=2) == ["Grande"]
    assert addresses(area_min=50, area_max=100) == ["Mediano"]
    assert addresses(area_max=50) == ["Chico"]
    assert client.get("/api/properties", params={"bedrooms_min": -1}).status_code == 422


def test_admin_changes_user_email(client, employee_client, employee_user, admin_user):
    response = client.patch(f"/api/users/{employee_user.id}", json={"email": "Nueva@Zorba.com"})
    assert response.status_code == 200
    assert response.json()["email"] == "nueva@zorba.com"

    login = employee_client.post("/api/auth/login", json={"email": "nueva@zorba.com", "password": EMPLOYEE_PASSWORD})
    assert login.status_code == 200

    duplicate = client.patch(f"/api/users/{employee_user.id}", json={"email": "ADMIN@zorba.com"})
    assert duplicate.status_code == 409
    assert client.patch(f"/api/users/{employee_user.id}", json={"email": "no-es-email"}).status_code == 422
    # Volver a poner el propio email no es un duplicado.
    assert client.patch(f"/api/users/{admin_user.id}", json={"email": "admin@zorba.com"}).status_code == 200


def test_dashboard_is_personal(client, employee_client):
    _create(client)
    _create(client, address="Calle 2")
    _create(employee_client, address="Calle 3")

    admin_summary = client.get("/api/dashboard").json()
    employee_summary = employee_client.get("/api/dashboard").json()
    assert admin_summary["summary"]["properties"] == 3
    assert admin_summary["summary"]["my_properties"] == 2
    assert employee_summary["summary"]["my_properties"] == 1
    assert admin_summary["agenda"] == [] and employee_summary["agenda"] == []
