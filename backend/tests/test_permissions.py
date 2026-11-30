"""Semana 6: permisos finos entre admin y empleado, y registro de auditoría."""

from datetime import UTC, datetime, timedelta

import pytest

from tests.test_relations import _at, _client, _history, _property


def _share(api, client_id, *user_ids):
    response = api.put(f"/api/clients/{client_id}/shares", json={"user_ids": list(user_ids)})
    assert response.status_code == 200, response.text


@pytest.fixture()
def shared_pair(client, employee_user):
    """Cliente del admin compartido con el empleado, y una propiedad del admin."""
    person, prop = _client(client), _property(client)
    _share(client, person["id"], employee_user.id)
    return person, prop


# ---------------------------------------------------------------------------
# Propiedades
# ---------------------------------------------------------------------------


def test_property_edit_only_by_creator_or_admin(client, employee_client):
    admin_prop = _property(client, "Del admin 100")
    own_prop = _property(employee_client, "Del empleado 200")

    forbidden = employee_client.patch(f"/api/properties/{admin_prop['id']}", json={"price": 1})
    assert forbidden.status_code == 403
    assert employee_client.patch(f"/api/properties/{own_prop['id']}", json={"price": 99000}).status_code == 200
    assert client.patch(f"/api/properties/{own_prop['id']}", json={"bedrooms": 3}).status_code == 200

    flags = {item["id"]: item["can_edit"] for item in employee_client.get("/api/properties").json()["items"]}
    assert flags == {admin_prop["id"]: False, own_prop["id"]: True}
    assert employee_client.get(f"/api/properties/{admin_prop['id']}").json()["can_edit"] is False
    assert all(item["can_edit"] for item in client.get("/api/properties").json()["items"])


def test_property_changes_are_logged(client, employee_client):
    prop = _property(client, "Lavalle 500")
    client.patch(f"/api/properties/{prop['id']}", json={"status": "reservada", "price": 110000})
    client.patch(f"/api/properties/{prop['id']}", json={"description": "Sin cambios relevantes"})

    history = _history(client, property_id=prop["id"])
    assert [item["kind"] for item in history] == ["propiedad_actualizada", "propiedad_creada"]
    assert "estado disponible → reservada" in history[0]["description"]
    assert "precio USD 120.000 → USD 110.000" in history[0]["description"]

    assert client.delete(f"/api/properties/{prop['id']}").status_code == 204
    deleted = _history(employee_client, kind="propiedad_eliminada")
    assert len(deleted) == 1 and "Lavalle 500" in deleted[0]["description"]


# ---------------------------------------------------------------------------
# Visitas, propuestas e intereses de un cliente compartido
# ---------------------------------------------------------------------------


def test_visit_edit_rules(client, employee_client, shared_pair, employee_user):
    person, prop = shared_pair
    base = {"client_id": person["id"], "property_id": prop["id"]}
    admins = client.post("/api/visits", json={**base, "scheduled_at": _at(1)}).json()
    assigned = client.post(
        "/api/visits", json={**base, "scheduled_at": _at(2), "assigned_to_id": employee_user.id}
    ).json()

    # Ve las dos (el cliente está compartido) pero solo edita la que tiene asignada.
    flags = {item["id"]: item["can_edit"] for item in employee_client.get("/api/visits").json()["items"]}
    assert flags == {admins["id"]: False, assigned["id"]: True}
    assert employee_client.patch(f"/api/visits/{admins['id']}", json={"status": "cancelada"}).status_code == 403
    done = employee_client.patch(f"/api/visits/{assigned['id']}", json={"status": "realizada"})
    assert done.status_code == 200 and done.json()["can_edit"] is True


def test_visit_creator_and_client_owner_can_edit(client, employee_client, employee_user):
    person, prop = _client(employee_client), _property(client)
    # El empleado es dueño del cliente: edita una visita que agendó el admin para sí mismo.
    visit = client.post(
        "/api/visits", json={"client_id": person["id"], "property_id": prop["id"], "scheduled_at": _at()}
    ).json()
    assert employee_client.patch(f"/api/visits/{visit['id']}", json={"notes": "Llevar llaves"}).status_code == 200


def test_proposal_edit_rules(client, employee_client, shared_pair):
    person, prop = shared_pair
    base = {"client_id": person["id"], "property_id": prop["id"]}
    admins = client.post("/api/proposals", json={**base, "amount": 100000}).json()
    own = employee_client.post("/api/proposals", json={**base, "amount": 95000}).json()

    assert employee_client.patch(f"/api/proposals/{admins['id']}", json={"status": "aceptada"}).status_code == 403
    assert employee_client.patch(f"/api/proposals/{own['id']}", json={"status": "retirada"}).status_code == 200
    flags = {item["id"]: item["can_edit"] for item in employee_client.get("/api/proposals").json()["items"]}
    assert flags == {admins["id"]: False, own["id"]: True}
    # El admin (y el dueño del cliente) editan todas.
    assert client.patch(f"/api/proposals/{own['id']}", json={"notes": "ok"}).status_code == 200


def test_interest_delete_rules(client, employee_client, shared_pair):
    person, prop = shared_pair
    interest = client.post(
        "/api/interests", json={"client_id": person["id"], "property_id": prop["id"], "level": "alto"}
    ).json()
    listed = employee_client.get("/api/interests").json()["items"]
    assert [item["can_delete"] for item in listed] == [False]
    # Lo puede editar (ve el cliente) pero no quitar.
    assert employee_client.patch(f"/api/interests/{interest['id']}", json={"level": "bajo"}).status_code == 200
    assert employee_client.delete(f"/api/interests/{interest['id']}").status_code == 403
    assert client.delete(f"/api/interests/{interest['id']}").status_code == 204


# ---------------------------------------------------------------------------
# Dueño de clientes
# ---------------------------------------------------------------------------


def test_admin_reassigns_client_owner(client, employee_client, employee_user, db):
    person = _client(client)
    _share(client, person["id"], employee_user.id)

    moved = client.patch(f"/api/clients/{person['id']}", json={"owner_id": employee_user.id})
    assert moved.status_code == 200, moved.text
    body = moved.json()
    assert body["owner"]["id"] == employee_user.id
    assert body["shared_with"] == []  # ya es el dueño

    history = _history(client, client_id=person["id"], kind="cliente_reasignado")
    assert "pasó de Admin a Empleado" in history[0]["description"]
    # Ahora es suyo: lo puede compartir y borrar.
    assert employee_client.put(f"/api/clients/{person['id']}/shares", json={"user_ids": []}).status_code == 200


def test_only_admin_reassigns_and_target_must_be_active(client, employee_client, employee_user, admin_user, db):
    own = _client(employee_client)
    denied = employee_client.patch(f"/api/clients/{own['id']}", json={"owner_id": admin_user.id})
    assert denied.status_code == 403

    employee_user.is_active = False
    db.commit()
    person = _client(client)
    invalid = client.patch(f"/api/clients/{person['id']}", json={"owner_id": employee_user.id})
    assert invalid.status_code == 422
    assert invalid.json()["detail"][0]["loc"] == ["body", "owner_id"]


# ---------------------------------------------------------------------------
# Auditoría
# ---------------------------------------------------------------------------


def test_deleted_client_history_is_admin_only(client, employee_client):
    person = _client(employee_client, "Marta", "Gómez")
    note = employee_client.post(
        "/api/activities", json={"kind": "nota", "description": "Busca 3 ambientes", "client_id": person["id"]}
    )
    assert note.status_code == 201
    assert employee_client.delete(f"/api/clients/{person['id']}").status_code == 204

    employee_kinds = {item["kind"] for item in _history(employee_client)}
    assert employee_kinds.isdisjoint({"nota", "cliente_creado", "cliente_eliminado"})

    admin_history = _history(client)
    kinds = [item["kind"] for item in admin_history]
    assert kinds[:3] == ["cliente_eliminado", "nota", "cliente_creado"]
    assert "Marta Gómez" in admin_history[0]["description"]


def test_activity_date_filters(client):
    person = _client(client)
    now = datetime.now(UTC)
    old = client.post(
        "/api/activities",
        json={
            "kind": "llamada",
            "description": "Llamada vieja",
            "client_id": person["id"],
            "occurred_at": (now - timedelta(days=10)).isoformat(),
        },
    )
    assert old.status_code == 201
    recent = _history(client, date_from=(now - timedelta(days=1)).isoformat())
    assert "llamada" not in {item["kind"] for item in recent}
    older = _history(client, date_to=(now - timedelta(days=5)).isoformat())
    assert [item["kind"] for item in older] == ["llamada"]
    assert client.get("/api/activities", params={"date_from": "2026-11-01T00:00:00"}).status_code == 422
