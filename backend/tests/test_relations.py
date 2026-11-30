"""Semana 4: intereses, visitas, propuestas, historial y agenda del dashboard."""

from datetime import UTC, datetime, timedelta

import pytest

from app.services.crm import local_text, money_text


def _client(api, first="Ana", last="Pérez"):
    response = api.post(
        "/api/clients",
        json={"first_name": first, "last_name": last, "phone": "+5491144445678", "client_type": "comprador"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _property(api, address="Av. Corrientes 1234"):
    response = api.post(
        "/api/properties",
        json={"address": address, "operation_type": "venta", "property_type": "departamento", "price": 120000},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _at(days=1, hour=15, minute=0) -> str:
    """Fecha futura en hora de Argentina, como la manda el frontend."""
    base = datetime.now(UTC) + timedelta(days=days)
    return base.replace(hour=hour + 3, minute=minute, second=0, microsecond=0).isoformat()


def _history(api, **params):
    return api.get("/api/activities", params=params).json()["items"]


@pytest.fixture()
def pair(client):
    return _client(client), _property(client)


# ---------------------------------------------------------------------------
# Intereses
# ---------------------------------------------------------------------------


def test_interest_crud_and_history(client, pair, admin_user):
    person, prop = pair
    created = client.post(
        "/api/interests", json={"client_id": person["id"], "property_id": prop["id"], "level": "alto", "notes": "Le gustó"}
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["level"] == "alto"
    assert body["client"] == {"id": person["id"], "name": "Ana Pérez", "phone": "+5491144445678"}
    assert body["property"]["address"] == "Av. Corrientes 1234"
    assert body["property"]["cover_thumb"] is None
    assert body["created_by"] == {"id": admin_user.id, "name": admin_user.name}

    duplicate = client.post("/api/interests", json={"client_id": person["id"], "property_id": prop["id"]})
    assert duplicate.status_code == 409

    assert client.get("/api/interests", params={"property_id": prop["id"]}).json()["total"] == 1
    assert client.get("/api/interests", params={"client_id": person["id"] + 99}).json()["total"] == 0

    assert client.patch(f"/api/interests/{body['id']}", json={"level": "bajo"}).json()["level"] == "bajo"
    assert client.delete(f"/api/interests/{body['id']}").status_code == 204

    kinds = [item["kind"] for item in _history(client, client_id=person["id"])]
    assert kinds == ["interes_eliminado", "interes_actualizado", "interes_agregado", "cliente_creado"]
    assert "alto → bajo" in _history(client, kind="interes_actualizado")[0]["description"]


def test_interest_validates_references(client, pair):
    person, _ = pair
    response = client.post("/api/interests", json={"client_id": person["id"], "property_id": 9999})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "property_id"]
    assert client.post("/api/interests", json={"client_id": person["id"], "property_id": 1, "level": "x"}).status_code == 422


# ---------------------------------------------------------------------------
# Visitas
# ---------------------------------------------------------------------------


def test_visit_defaults_to_me_and_creates_interest(client, pair, admin_user):
    person, prop = pair
    response = client.post(
        "/api/visits", json={"client_id": person["id"], "property_id": prop["id"], "scheduled_at": _at()}
    )
    assert response.status_code == 201, response.text
    visit = response.json()
    assert visit["status"] == "programada"
    assert visit["duration_minutes"] == 60
    assert visit["assigned_to"] == {"id": admin_user.id, "name": admin_user.name}

    interests = client.get("/api/interests", params={"client_id": person["id"]}).json()["items"]
    assert [item["level"] for item in interests] == ["medio"]
    kinds = {item["kind"] for item in _history(client, property_id=prop["id"])}
    assert kinds == {"propiedad_creada", "interes_agregado", "visita_programada"}

    # Una segunda visita no duplica el interés.
    client.post(
        "/api/visits",
        json={"client_id": person["id"], "property_id": prop["id"], "scheduled_at": _at(days=2)},
    )
    assert client.get("/api/interests", params={"client_id": person["id"]}).json()["total"] == 1


def test_visit_requires_timezone(client, pair):
    person, prop = pair
    naive = (datetime.now() + timedelta(days=1)).replace(microsecond=0).isoformat()
    response = client.post("/api/visits", json={"client_id": person["id"], "property_id": prop["id"], "scheduled_at": naive})
    assert response.status_code == 422


def test_visit_overlap_is_409_unless_allowed(client, employee_client, pair, employee_user):
    person, prop = pair
    base = {"client_id": person["id"], "property_id": prop["id"]}
    first = client.post("/api/visits", json={**base, "scheduled_at": _at(hour=15), "duration_minutes": 60}).json()

    clash = client.post("/api/visits", json={**base, "scheduled_at": _at(hour=15, minute=30)})
    assert clash.status_code == 409
    body = clash.json()
    assert "ya tiene una visita" in body["detail"]
    assert [item["id"] for item in body["conflicts"]] == [first["id"]]

    # Pegada a la anterior no choca; con allow_overlap se agenda igual.
    assert client.post("/api/visits", json={**base, "scheduled_at": _at(hour=16)}).status_code == 201
    forced = client.post("/api/visits", json={**base, "scheduled_at": _at(hour=15, minute=30), "allow_overlap": True})
    assert forced.status_code == 201

    # Otro responsable no choca con mi agenda.
    other = client.post(
        "/api/visits", json={**base, "scheduled_at": _at(hour=15), "assigned_to_id": employee_user.id}
    )
    assert other.status_code == 201
    assert other.json()["assigned_to"]["id"] == employee_user.id

    # Una visita cancelada libera el horario.
    client.patch(f"/api/visits/{first['id']}", json={"status": "cancelada"})
    client.patch(f"/api/visits/{forced.json()['id']}", json={"status": "cancelada"})
    assert client.post("/api/visits", json={**base, "scheduled_at": _at(hour=15)}).status_code == 201


def test_visit_reschedule_checks_overlap(client, pair):
    person, prop = pair
    base = {"client_id": person["id"], "property_id": prop["id"]}
    client.post("/api/visits", json={**base, "scheduled_at": _at(hour=10)})
    later = client.post("/api/visits", json={**base, "scheduled_at": _at(hour=12)}).json()

    assert client.patch(f"/api/visits/{later['id']}", json={"scheduled_at": _at(hour=10, minute=30)}).status_code == 409
    moved = client.patch(f"/api/visits/{later['id']}", json={"scheduled_at": _at(hour=13)})
    assert moved.status_code == 200
    # Cambiar solo las notas no revisa el horario; queda en el historial sin su contenido.
    before = len(_history(client, client_id=person["id"]))
    assert client.patch(f"/api/visits/{later['id']}", json={"notes": "Llevar llaves"}).status_code == 200
    history = _history(client, client_id=person["id"])
    assert len(history) == before + 1
    assert history[0]["description"].endswith("notas actualizadas.") and "Llevar llaves" not in history[0]["description"]
    assert "reprogramada para el" in _history(client, kind="visita_actualizada")[1]["description"]


def test_visit_close_with_feedback(client, pair):
    person, prop = pair
    visit = client.post(
        "/api/visits", json={"client_id": person["id"], "property_id": prop["id"], "scheduled_at": _at()}
    ).json()
    response = client.patch(
        f"/api/visits/{visit['id']}", json={"status": "realizada", "feedback": "Quiere volver con la pareja"}
    )
    assert response.status_code == 200
    assert response.json()["feedback"] == "Quiere volver con la pareja"
    description = _history(client, kind="visita_actualizada")[0]["description"]
    assert "marcada como realizada" in description and "Quiere volver" in description
    assert client.patch(f"/api/visits/{visit['id']}", json={"status": "otra"}).status_code == 422


def test_visit_filters(client, employee_client, pair, admin_user, employee_user):
    person, prop = pair
    base = {"client_id": person["id"], "property_id": prop["id"]}
    client.post("/api/visits", json={**base, "scheduled_at": _at(days=3)})
    client.post("/api/visits", json={**base, "scheduled_at": _at(days=1)})
    client.post("/api/visits", json={**base, "scheduled_at": _at(days=2), "assigned_to_id": employee_user.id})

    mine = client.get("/api/visits", params={"assigned_to": admin_user.id}).json()
    assert mine["total"] == 2
    dates = [item["scheduled_at"] for item in mine["items"]]
    assert dates == sorted(dates)
    newest_first = client.get("/api/visits", params={"assigned_to": admin_user.id, "order": "desc"}).json()["items"]
    assert [item["id"] for item in newest_first] == [item["id"] for item in reversed(mine["items"])]

    # Desde después de la visita de mañana hasta antes de la de dentro de 3 días: solo la de pasado mañana.
    window = {"date_from": _at(days=1, hour=16), "date_to": _at(days=3, hour=15)}
    assert client.get("/api/visits", params=window).json()["total"] == 1
    window = {"date_from": _at(days=1, hour=16), "date_to": _at(days=4)}
    assert client.get("/api/visits", params=window).json()["total"] == 2
    assert employee_client.get("/api/visits", params={"assigned_to": employee_user.id}).json()["total"] == 1


def test_only_admin_deletes_visits_and_proposals(client, employee_client, pair):
    person, prop = pair
    base = {"client_id": person["id"], "property_id": prop["id"]}
    visit = client.post("/api/visits", json={**base, "scheduled_at": _at()}).json()
    proposal = client.post("/api/proposals", json={**base, "amount": 100000}).json()

    assert employee_client.delete(f"/api/visits/{visit['id']}").status_code == 403
    assert employee_client.delete(f"/api/proposals/{proposal['id']}").status_code == 403
    assert client.delete(f"/api/visits/{visit['id']}").status_code == 204
    assert client.delete(f"/api/proposals/{proposal['id']}").status_code == 204
    assert client.get(f"/api/visits/{visit['id']}").status_code == 404

    # El borrado queda en el historial, con quién lo hizo.
    history = _history(client, client_id=person["id"])
    deleted = {item["kind"]: item for item in history if item["kind"].endswith("_eliminada")}
    assert set(deleted) == {"visita_eliminada", "propuesta_eliminada"}
    assert "USD 100.000" in deleted["propuesta_eliminada"]["description"]
    assert all(item["user"]["name"] for item in deleted.values())
    assert all(not item["is_manual"] for item in deleted.values())


def test_visit_duration_change_is_logged(client, pair):
    person, prop = pair
    visit = client.post(
        "/api/visits", json={"client_id": person["id"], "property_id": prop["id"], "scheduled_at": _at()}
    ).json()
    response = client.patch(f"/api/visits/{visit['id']}", json={"duration_minutes": 90})
    assert response.status_code == 200
    assert response.json()["duration_minutes"] == 90
    updates = [item for item in _history(client, client_id=person["id"]) if item["kind"] == "visita_actualizada"]
    assert len(updates) == 1
    assert "duración 60 → 90 min" in updates[0]["description"]


def test_ensure_interest_reuses_existing_after_race(db, admin_user):
    """Si otra solicitud creó el interés al mismo tiempo, se reutiliza sin romper la transacción."""
    from app.models.client import Client
    from app.models.crm import Activity, Interest
    from app.models.property import Property
    from app.services.crm import ensure_interest

    person = Client(first_name="Eva", last_name="Paz", phone="1155550000", client_type="comprador")
    item = Property(
        address="Calle Falsa 123", operation_type="venta", status="disponible", property_type="departamento",
        price=100000, currency="USD", created_by_id=admin_user.id,
    )
    db.add_all([person, item])
    db.flush()
    # Simula la carrera: el interés existe en la base, pero la primera consulta no lo vio.
    db.add(Interest(client_id=person.id, property_id=item.id, level="alto", created_by_id=admin_user.id))
    db.flush()

    calls = {"n": 0}
    real_scalar = db.scalar

    def first_miss(query, *args, **kwargs):
        calls["n"] += 1
        return None if calls["n"] == 1 else real_scalar(query, *args, **kwargs)

    db.scalar = first_miss
    try:
        interest = ensure_interest(db, person, item, admin_user)
    finally:
        db.scalar = real_scalar
    assert interest is not None and interest.level == "alto"
    db.flush()
    assert db.query(Interest).filter_by(client_id=person.id).count() == 1
    assert db.query(Activity).filter_by(kind="interes_agregado", client_id=person.id).count() == 0


# ---------------------------------------------------------------------------
# Propuestas
# ---------------------------------------------------------------------------


def test_proposal_flow(client, pair):
    person, prop = pair
    base = {"client_id": person["id"], "property_id": prop["id"]}
    assert client.post("/api/proposals", json={**base, "amount": 0}).status_code == 422
    assert client.post("/api/proposals", json={**base, "amount": 10, "currency": "EUR"}).status_code == 422

    created = client.post("/api/proposals", json={**base, "amount": 115000, "notes": "Contado"})
    assert created.status_code == 201
    proposal = created.json()
    assert proposal["status"] == "pendiente" and proposal["currency"] == "USD"
    assert client.get("/api/interests", params=base).json()["total"] == 1

    updated = client.patch(f"/api/proposals/{proposal['id']}", json={"status": "contraoferta", "amount": 118000})
    assert updated.status_code == 200
    description = _history(client, kind="propuesta_actualizada")[0]["description"]
    assert "contraoferta" in description and "USD 115.000 → USD 118.000" in description
    assert "USD 115.000" in _history(client, kind="propuesta_creada")[0]["description"]

    # Null explícito en el monto no lo borra.
    assert client.patch(f"/api/proposals/{proposal['id']}", json={"amount": None}).json()["amount"] == 118000
    assert client.get("/api/proposals", params={"status": "contraoferta"}).json()["total"] == 1
    assert client.get("/api/proposals", params={"status": "aceptada"}).json()["total"] == 0


# ---------------------------------------------------------------------------
# Actividades manuales
# ---------------------------------------------------------------------------


def test_manual_activities(client, employee_client, pair):
    person, prop = pair
    assert client.post("/api/activities", json={"kind": "nota", "description": "Sin vínculo"}).status_code == 422
    assert client.post(
        "/api/activities", json={"kind": "visita_programada", "description": "x", "client_id": person["id"]}
    ).status_code == 422
    assert client.post(
        "/api/activities", json={"kind": "nota", "description": "   ", "client_id": person["id"]}
    ).status_code == 422

    note = client.post(
        "/api/activities", json={"kind": "llamada", "description": "Pidió fotos del baño", "client_id": person["id"]}
    )
    assert note.status_code == 201
    note = note.json()
    assert note["is_manual"] is True and note["property"] is None

    employee_note = employee_client.post(
        "/api/activities", json={"kind": "nota", "description": "Pasar por la tarde", "property_id": prop["id"]}
    ).json()

    # El empleado no borra notas ajenas; sí las suyas. El admin borra cualquiera.
    assert employee_client.delete(f"/api/activities/{note['id']}").status_code == 403
    assert employee_client.delete(f"/api/activities/{employee_note['id']}").status_code == 204
    assert client.delete(f"/api/activities/{note['id']}").status_code == 204

    client.post("/api/interests", json={"client_id": person["id"], "property_id": prop["id"]})
    automatic = _history(client, kind="interes_agregado")[0]
    assert automatic["is_manual"] is False
    assert client.delete(f"/api/activities/{automatic['id']}").status_code == 409


def test_history_survives_deleting_client(client, pair):
    person, prop = pair
    base = {"client_id": person["id"], "property_id": prop["id"]}
    client.post("/api/visits", json={**base, "scheduled_at": _at()})
    client.post("/api/proposals", json={**base, "amount": 99000})

    assert client.delete(f"/api/clients/{person['id']}").status_code == 204
    assert client.get("/api/visits", params={"property_id": prop["id"]}).json()["total"] == 0
    assert client.get("/api/proposals", params={"property_id": prop["id"]}).json()["total"] == 0
    assert client.get("/api/interests", params={"property_id": prop["id"]}).json()["total"] == 0

    history = [item for item in _history(client, property_id=prop["id"]) if item["kind"] != "propiedad_creada"]
    assert len(history) == 3
    assert all(item["client"] is None for item in history)
    assert any("Ana Pérez" in item["description"] for item in history)


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------


def test_dashboard_agenda_is_my_upcoming_visits(client, employee_client, pair, employee_user):
    person, prop = pair
    base = {"client_id": person["id"], "property_id": prop["id"]}
    for days in (3, 1, 2):
        client.post("/api/visits", json={**base, "scheduled_at": _at(days=days)})
    cancelled = client.post("/api/visits", json={**base, "scheduled_at": _at(days=4)}).json()
    client.patch(f"/api/visits/{cancelled['id']}", json={"status": "cancelada"})
    client.post("/api/visits", json={**base, "scheduled_at": _at(days=1, hour=9), "assigned_to_id": employee_user.id})
    client.post("/api/proposals", json={**base, "amount": 1000})

    mine = client.get("/api/dashboard").json()
    assert mine["summary"]["agenda"] == 3
    assert mine["summary"]["pending_proposals"] == 1
    dates = [item["scheduled_at"] for item in mine["agenda"]]
    assert len(dates) == 3 and dates == sorted(dates)

    employee = employee_client.get("/api/dashboard").json()
    assert employee["summary"]["agenda"] == 1
    assert employee["agenda"][0]["client"]["name"] == "Ana Pérez"


def test_text_helpers():
    assert money_text(1234567, "USD") == "USD 1.234.567"
    assert money_text(1500.5, "ARS") == "ARS 1.500,50"
    assert local_text(datetime(2026, 12, 1, 18, 30, tzinfo=UTC)) == "01/12/2026 15:30"


def test_user_options_for_everyone(client, employee_client, admin_user, employee_user, db):
    employee_user.is_active = False
    db.commit()
    assert client.get("/api/users/options").json() == [{"id": admin_user.id, "name": admin_user.name}]
    employee_user.is_active = True
    db.commit()
    names = [item["name"] for item in employee_client.get("/api/users/options").json()]
    assert set(names) == {admin_user.name, employee_user.name}
    # El listado completo sigue siendo solo para admin.
    assert employee_client.get("/api/users").status_code == 403
