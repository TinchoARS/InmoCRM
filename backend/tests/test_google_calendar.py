"""Semana 5: agenda personal sincronizada con el Google Calendar de cada usuario."""

from datetime import UTC, datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import jwt
import pytest

from app.core.config import settings
from app.main import app
from app.models.crm import Visit
from app.models.google_calendar import GoogleCalendarConnection, GooglePendingDeletion
from app.services.google_calendar import (
    REVOKED_MESSAGE,
    GoogleApi,
    GoogleCalendarError,
    get_google_api,
)


class FakeGoogle:
    """Google Calendar en memoria: eventos por id y llamadas registradas."""

    def __init__(self):
        self.events: dict[str, dict] = {}
        self.revoked: list[str] = []
        self.verifiers: list[str] = []
        self.fail_refresh = False
        self.fail_insert = False
        self.fail_delete = False
        self.fail_revoke = False
        self.fail_list = False
        self.inserts = 0
        self.list_calls = 0

    def authorization_url(self, state, code_challenge):
        return GoogleApi().authorization_url(state, code_challenge)

    def exchange_code(self, code, code_verifier):
        self.verifiers.append(code_verifier)
        scope = "openid email" if code == "sin-calendario" else (
            "openid email https://www.googleapis.com/auth/calendar.events.owned"
        )
        return {
            "access_token": "access",
            "refresh_token": f"refresh-{code}",
            "scope": scope,
            "id_token": jwt.encode({"email": f"{code}@gmail.com"}, "x" * 32, algorithm="HS256"),
        }

    def refresh_access_token(self, refresh_token):
        if self.fail_refresh:
            raise GoogleCalendarError(REVOKED_MESSAGE, revoked=True)
        return f"access-{refresh_token}"

    def insert_event(self, access_token, calendar_id, body):
        if self.fail_insert:
            raise GoogleCalendarError("Google Calendar respondió un error (500) al crear el evento.")
        event_id = body["id"]
        if event_id in self.events:
            raise GoogleCalendarError("El evento ya existe en Google Calendar.", conflict=True)
        self.inserts += 1
        self.events[event_id] = {"token": access_token, "body": body}
        return event_id

    def update_event(self, access_token, calendar_id, event_id, body):
        if event_id not in self.events:
            raise GoogleCalendarError("El evento ya no existe en Google Calendar.", not_found=True)
        self.events[event_id] = {"token": access_token, "body": body}

    def list_events(self, access_token, calendar_id, *, time_min, page_token=None):
        if self.fail_list:
            raise GoogleCalendarError("Google Calendar respondió un error (500) al leer los eventos.")
        self.list_calls += 1
        items = [
            {
                "id": event_id,
                "status": event.get("status", "confirmed"),
                "start": event["body"]["start"],
                "end": event["body"]["end"],
                "updated": event.get("updated", "2000-01-01T00:00:00Z"),
            }
            for event_id, event in self.events.items()
        ]
        # Dos páginas, para probar la paginación.
        half = len(items) // 2
        return {"items": items[half:]} if page_token else {"items": items[:half], "nextPageToken": "p2"}

    def move(self, event_id, start: datetime, minutes: int, *, updated: datetime | None = None, all_day=False):
        """Simula que el usuario movió el evento a mano en Google Calendar."""
        local = start.astimezone(timezone(timedelta(hours=-3)))
        event = self.events[event_id]
        if all_day:
            event["body"] = {**event["body"], "start": {"date": local.date().isoformat()},
                             "end": {"date": (local + timedelta(days=1)).date().isoformat()}}
        else:
            event["body"] = {
                **event["body"],
                "start": {"dateTime": local.isoformat(), "timeZone": "America/Argentina/Buenos_Aires"},
                "end": {"dateTime": (local + timedelta(minutes=minutes)).isoformat()},
            }
        stamp = updated or datetime.now(UTC) + timedelta(minutes=1)
        event["updated"] = stamp.isoformat().replace("+00:00", "Z")

    def delete_event(self, access_token, calendar_id, event_id):
        if self.fail_delete:
            raise GoogleCalendarError("Google Calendar respondió un error (503) al borrar el evento.")
        self.events.pop(event_id, None)

    def revoke(self, token):
        if self.fail_revoke:
            raise GoogleCalendarError("No se pudo quitar el permiso en Google. Probá de nuevo en un rato.")
        self.revoked.append(token)


@pytest.fixture()
def google(client, monkeypatch):
    monkeypatch.setattr(settings, "google_client_id", "client-id-de-prueba")
    monkeypatch.setattr(settings, "google_client_secret", "secreto-de-prueba")
    fake = FakeGoogle()
    app.dependency_overrides[get_google_api] = lambda: fake
    return fake


def _connect(api, code="ana"):
    started = api.post("/api/google-calendar/connect")
    assert started.status_code == 200, started.text
    state = parse_qs(urlparse(started.json()["authorization_url"]).query)["state"][0]
    response = api.post("/api/google-calendar/callback", json={"code": code, "state": state})
    assert response.status_code == 200, response.text
    return response.json()


def _client(api, first="Ana"):
    response = api.post(
        "/api/clients",
        json={"first_name": first, "last_name": "Pérez", "phone": "+5491144445678", "client_type": "comprador"},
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


def _at(days=1, hour=15) -> str:
    base = datetime.now(UTC) + timedelta(days=days)
    return base.replace(hour=hour + 3, minute=0, second=0, microsecond=0).isoformat()


def _visit(api, person, prop, **extra):
    body = {"client_id": person["id"], "property_id": prop["id"], "scheduled_at": _at(), **extra}
    response = api.post("/api/visits", json=body)
    assert response.status_code == 201, response.text
    return response.json()


# ---------------------------------------------------------------------------
# Conexión
# ---------------------------------------------------------------------------


def test_status_when_not_configured(client):
    body = client.get("/api/google-calendar").json()
    assert body == {
        "enabled": False, "connected": False, "status": None, "google_email": None,
        "reminder_minutes": [], "last_error": None, "connected_at": None,
    }
    assert client.post("/api/google-calendar/connect").status_code == 503


def test_connect_builds_google_url_with_pkce_and_state(client, google):
    url = client.post("/api/google-calendar/connect").json()["authorization_url"]
    parsed = urlparse(url)
    params = parse_qs(parsed.query)
    assert parsed.netloc == "accounts.google.com"
    assert params["client_id"] == ["client-id-de-prueba"]
    assert params["access_type"] == ["offline"]
    assert params["code_challenge_method"] == ["S256"]
    assert "https://www.googleapis.com/auth/calendar.events.owned" in params["scope"][0]
    assert params["redirect_uri"] == [settings.google_redirect_uri]
    # El state no sirve como token de sesión del CRM.
    state = params["state"][0]
    assert client.get("/api/clients", headers={"Authorization": f"Bearer {state}"}).status_code == 401


def test_callback_stores_encrypted_token_and_status(client, google, db, admin_user):
    body = _connect(client, code="ana")
    assert body["connected"] is True
    assert body["status"] == "conectado"
    assert body["google_email"] == "ana@gmail.com"
    assert body["reminder_minutes"] == [60, 1440]
    assert google.verifiers and len(google.verifiers[0]) >= 43

    connection = db.query(GoogleCalendarConnection).one()
    assert connection.user_id == admin_user.id
    assert "refresh-ana" not in connection.refresh_token_encrypted
    assert client.get("/api/google-calendar").json()["connected"] is True


def test_callback_rejects_other_users_state_and_garbage(client, employee_client, google):
    started = client.post("/api/google-calendar/connect").json()["authorization_url"]
    state = parse_qs(urlparse(started).query)["state"][0]
    stolen = employee_client.post("/api/google-calendar/callback", json={"code": "x", "state": state})
    assert stolen.status_code == 400
    assert "otro usuario" in stolen.json()["detail"]
    garbage = client.post("/api/google-calendar/callback", json={"code": "x", "state": "no-es-un-state"})
    assert garbage.status_code == 400


def test_callback_requires_calendar_permission(client, google):
    started = client.post("/api/google-calendar/connect").json()["authorization_url"]
    state = parse_qs(urlparse(started).query)["state"][0]
    response = client.post("/api/google-calendar/callback", json={"code": "sin-calendario", "state": state})
    assert response.status_code == 400
    assert "calendario" in response.json()["detail"]
    assert client.get("/api/google-calendar").json()["connected"] is False


def test_google_endpoints_require_auth(anon_client):
    assert anon_client.get("/api/google-calendar").status_code == 401
    assert anon_client.post("/api/google-calendar/connect").status_code == 401


# ---------------------------------------------------------------------------
# Sincronización de visitas
# ---------------------------------------------------------------------------


def test_connecting_syncs_upcoming_visits(client, google):
    person, prop = _client(client), _property(client)
    upcoming = _visit(client, person, prop)
    assert upcoming["google_synced"] is False  # todavía no estaba conectado

    body = _connect(client)
    assert body["synced"] == 1 and body["failed"] == 0
    assert len(google.events) == 1
    visit = client.get(f"/api/visits/{upcoming['id']}").json()
    assert visit["google_synced"] is True
    assert visit["google_sync_error"] is None


def test_visit_lifecycle_creates_updates_and_deletes_event(client, google):
    _connect(client)
    person, prop = _client(client), _property(client)
    visit = _visit(client, person, prop, duration_minutes=45, notes="Llevar llaves")
    assert visit["google_synced"] is True
    (event_id, event), = google.events.items()
    body = event["body"]
    assert body["summary"] == "Visita: Ana Pérez · Av. Corrientes 1234"
    assert body["start"]["timeZone"] == "America/Argentina/Buenos_Aires"
    assert body["start"]["dateTime"].endswith("15:00:00-03:00")
    assert body["end"]["dateTime"].endswith("15:45:00-03:00")
    assert body["reminders"] == {
        "useDefault": False,
        "overrides": [{"method": "popup", "minutes": 60}, {"method": "popup", "minutes": 1440}],
    }
    assert "+5491144445678" in body["description"] and "Llevar llaves" in body["description"]
    assert f"/dashboard/clientes/{person['id']}" in body["description"]
    assert body["extendedProperties"]["private"]["crmVisitId"] == str(visit["id"])

    moved = client.patch(f"/api/visits/{visit['id']}", json={"scheduled_at": _at(days=2, hour=10)})
    assert moved.status_code == 200
    assert list(google.events) == [event_id]  # mismo evento, actualizado
    assert google.events[event_id]["body"]["start"]["dateTime"].endswith("10:00:00-03:00")

    done = client.patch(f"/api/visits/{visit['id']}", json={"status": "realizada"})
    assert done.json()["google_synced"] is True  # ya pasó: queda como registro
    assert event_id in google.events

    client.patch(f"/api/visits/{visit['id']}", json={"status": "programada"})
    cancelled = client.patch(f"/api/visits/{visit['id']}", json={"status": "cancelada"})
    assert cancelled.json()["google_synced"] is False
    assert google.events == {}


def test_deleting_visit_client_or_property_removes_events(client, google):
    _connect(client)
    person, prop = _client(client), _property(client)
    first = _visit(client, person, prop)
    other_prop = _property(client, "Gorriti 4500")
    _visit(client, person, other_prop, scheduled_at=_at(days=3))
    other_person = _client(client, "Luis")
    _visit(client, other_person, other_prop, scheduled_at=_at(days=4))
    assert len(google.events) == 3

    assert client.delete(f"/api/visits/{first['id']}").status_code == 204
    assert len(google.events) == 2
    assert client.delete(f"/api/clients/{person['id']}").status_code == 204
    assert len(google.events) == 1
    assert client.delete(f"/api/properties/{other_prop['id']}").status_code == 204
    assert google.events == {}


def test_reassigning_moves_event_between_calendars(client, employee_client, google, employee_user):
    _connect(client, code="admin")
    _connect(employee_client, code="valen")
    person, prop = _client(client), _property(client)
    visit = _visit(client, person, prop)
    (old_id, old_event), = google.events.items()
    assert old_event["token"] == "access-refresh-admin"

    moved = client.patch(f"/api/visits/{visit['id']}", json={"assigned_to_id": employee_user.id})
    assert moved.status_code == 200
    assert moved.json()["google_synced"] is True
    (new_id, new_event), = google.events.items()
    assert new_id == old_id == f"crmvisita{visit['id']}"
    assert new_event["token"] == "access-refresh-valen"


def test_assignee_without_calendar_only_loses_the_old_event(client, google, employee_user):
    _connect(client)
    person, prop = _client(client), _property(client)
    visit = _visit(client, person, prop)
    moved = client.patch(f"/api/visits/{visit['id']}", json={"assigned_to_id": employee_user.id})
    assert moved.json()["google_synced"] is False
    assert moved.json()["google_sync_error"] is None
    assert google.events == {}


def test_event_deleted_by_hand_in_google_is_recreated(client, google):
    _connect(client)
    person, prop = _client(client), _property(client)
    visit = _visit(client, person, prop)
    google.events.clear()
    client.patch(f"/api/visits/{visit['id']}", json={"notes": "Cambio"})
    assert len(google.events) == 1


def test_google_errors_never_break_the_agenda(client, google, db):
    _connect(client)
    person, prop = _client(client), _property(client)
    google.fail_insert = True
    visit = _visit(client, person, prop)
    assert visit["google_synced"] is False
    assert "500" in visit["google_sync_error"]

    google.fail_insert = False
    retried = client.post("/api/google-calendar/sync").json()
    assert retried["synced"] == 1 and retried["failed"] == 0
    assert client.get(f"/api/visits/{visit['id']}").json()["google_sync_error"] is None


def test_revoked_access_marks_connection(client, google):
    _connect(client)
    person, prop = _client(client), _property(client)
    google.fail_refresh = True
    visit = _visit(client, person, prop)
    assert visit["google_sync_error"] == REVOKED_MESSAGE
    status = client.get("/api/google-calendar").json()
    assert status["connected"] is False
    assert status["status"] == "revocado"
    assert status["last_error"] == REVOKED_MESSAGE
    assert client.post("/api/google-calendar/sync").status_code == 409

    # Reconectar lo deja como nuevo y copia lo pendiente.
    google.fail_refresh = False
    body = _connect(client, code="nuevo")
    assert body["connected"] is True and body["synced"] == 1


def test_revoked_connection_keeps_event_and_reconnect_updates_it(client, google):
    _connect(client)
    person, prop = _client(client), _property(client)
    visit = _visit(client, person, prop)
    (event_id,) = google.events
    google.fail_refresh = True
    client.patch(f"/api/visits/{visit['id']}", json={"notes": "a"})  # acá se detecta el rechazo
    edited = client.patch(f"/api/visits/{visit['id']}", json={"notes": "b"}).json()
    assert edited["google_sync_error"] == REVOKED_MESSAGE
    google.fail_refresh = False
    _connect(client, code="otra-vez")
    assert list(google.events) == [event_id]  # mismo evento, sin duplicar
    assert "Notas: b" in google.events[event_id]["body"]["description"]


def test_reminder_settings_apply_to_upcoming_events(client, google):
    _connect(client)
    person, prop = _client(client), _property(client)
    _visit(client, person, prop)
    response = client.patch("/api/google-calendar", json={"reminder_minutes": [1440, 30, 30]})
    assert response.status_code == 200
    assert response.json()["reminder_minutes"] == [30, 1440]
    (event,) = google.events.values()
    assert event["body"]["reminders"]["overrides"] == [
        {"method": "popup", "minutes": 30}, {"method": "popup", "minutes": 1440}
    ]
    too_many = client.patch("/api/google-calendar", json={"reminder_minutes": [1, 2, 3, 4, 5, 6]})
    assert too_many.status_code == 422
    too_far = client.patch("/api/google-calendar", json={"reminder_minutes": [50000]})
    assert too_far.status_code == 422


def test_disconnect_removes_future_events_and_revokes(client, google, db):
    _connect(client, code="ana")
    person, prop = _client(client), _property(client)
    visit = _visit(client, person, prop)
    assert client.delete("/api/google-calendar").status_code == 204
    assert google.events == {}
    assert google.revoked == ["refresh-ana"]
    assert db.query(GoogleCalendarConnection).count() == 0
    assert client.get(f"/api/visits/{visit['id']}").json()["google_synced"] is False
    # Desconectar dos veces no es un error.
    assert client.delete("/api/google-calendar").status_code == 204


def test_each_user_only_touches_own_connection(client, employee_client, google):
    _connect(client)
    assert employee_client.get("/api/google-calendar").json()["connected"] is False
    assert employee_client.delete("/api/google-calendar").status_code == 204
    assert client.get("/api/google-calendar").json()["connected"] is True


def test_sync_disabled_without_credentials(client, db):
    person, prop = _client(client), _property(client)
    visit = _visit(client, person, prop)
    assert visit["google_synced"] is False and visit["google_sync_error"] is None
    assert db.get(Visit, visit["id"]).google_event_id is None


# ---------------------------------------------------------------------------
# Casos del code review cruzado
# ---------------------------------------------------------------------------


def test_deactivated_assignee_gets_no_more_events(client, employee_client, google, employee_user, db):
    _connect(employee_client, code="valen")
    person, prop = _client(client), _property(client)
    visit = _visit(client, person, prop, assigned_to_id=employee_user.id)
    assert len(google.events) == 1
    employee_user.is_active = False
    db.commit()
    edited = client.patch(f"/api/visits/{visit['id']}", json={"notes": "Datos nuevos del cliente"})
    assert edited.status_code == 200
    assert google.events == {}  # se borra y no se vuelve a escribir


def test_event_creation_is_idempotent(client, google, db):
    _connect(client)
    person, prop = _client(client), _property(client)
    visit = _visit(client, person, prop)
    # Otro pedido simultáneo lo creó pero el CRM no llegó a guardar el id.
    row = db.get(Visit, visit["id"])
    row.google_event_id = None
    row.google_event_owner_id = None
    db.commit()
    client.patch(f"/api/visits/{visit['id']}", json={"notes": "otra vez"})
    assert google.inserts == 1
    assert list(google.events) == [f"crmvisita{visit['id']}"]
    assert google.events[f"crmvisita{visit['id']}"]["body"]["status"] == "confirmed"


def test_failed_cancellation_is_retried_on_sync(client, google):
    _connect(client)
    person, prop = _client(client), _property(client)
    visit = _visit(client, person, prop)
    google.fail_delete = True
    cancelled = client.patch(f"/api/visits/{visit['id']}", json={"status": "cancelada"}).json()
    assert "503" in cancelled["google_sync_error"]
    assert len(google.events) == 1
    google.fail_delete = False
    result = client.post("/api/google-calendar/sync").json()
    assert result["failed"] == 0
    assert google.events == {}


def test_failed_delete_of_visit_is_queued_and_retried(client, google, db):
    _connect(client)
    person, prop = _client(client), _property(client)
    visit = _visit(client, person, prop)
    google.fail_delete = True
    assert client.delete(f"/api/visits/{visit['id']}").status_code == 204
    assert len(google.events) == 1
    assert db.query(GooglePendingDeletion).count() == 1
    google.fail_delete = False
    client.post("/api/google-calendar/sync")
    assert google.events == {}
    assert db.query(GooglePendingDeletion).count() == 0


def test_reassign_to_revoked_assignee_still_cleans_old_calendar(client, employee_client, google, employee_user, db):
    _connect(client, code="admin")
    _connect(employee_client, code="valen")
    connection = db.query(GoogleCalendarConnection).filter_by(user_id=employee_user.id).one()
    connection.status = "revocado"
    db.commit()
    person, prop = _client(client), _property(client)
    visit = _visit(client, person, prop)
    assert len(google.events) == 1
    moved = client.patch(f"/api/visits/{visit['id']}", json={"assigned_to_id": employee_user.id}).json()
    assert google.events == {}  # el anterior ya no recibe avisos
    assert moved["google_sync_error"] == REVOKED_MESSAGE


def test_switching_google_account_cleans_previous_calendar(client, google):
    _connect(client, code="vieja")
    person, prop = _client(client), _property(client)
    _visit(client, person, prop)
    (event,) = google.events.values()
    assert event["token"] == "access-refresh-vieja"
    body = _connect(client, code="nueva")
    assert body["google_email"] == "nueva@gmail.com"
    (event,) = google.events.values()
    assert event["token"] == "access-refresh-nueva"


def test_disconnect_keeps_connection_if_google_does_not_revoke(client, google):
    _connect(client, code="ana")
    person, prop = _client(client), _property(client)
    _visit(client, person, prop)
    google.fail_revoke = True
    response = client.delete("/api/google-calendar")
    assert response.status_code == 502
    assert google.events == {}  # los eventos igual se sacaron
    assert client.get("/api/google-calendar").json()["connected"] is True
    google.fail_revoke = False
    assert client.delete("/api/google-calendar").status_code == 204
    assert google.revoked == ["refresh-ana"]


# ---------------------------------------------------------------------------
# Cambios hechos en Google Calendar → CRM
# ---------------------------------------------------------------------------


def _start(days=3, hour=11, minute=30) -> datetime:
    return datetime.fromisoformat(_at(days=days, hour=hour)).replace(minute=minute)


def test_moving_event_in_google_reschedules_visit(client, google):
    _connect(client)
    person, prop = _client(client), _property(client)
    visit = _visit(client, person, prop, duration_minutes=60)
    other = _visit(client, _client(client, "Bea"), prop, scheduled_at=_at(days=2))
    event_id = f"crmvisita{visit['id']}"
    google.move(event_id, _start(), 90)

    response = client.post("/api/google-calendar/pull")
    assert response.status_code == 200, response.text
    assert response.json() == {"updated": 1}
    moved = client.get(f"/api/visits/{visit['id']}").json()
    assert datetime.fromisoformat(moved["scheduled_at"]) == _start()
    assert moved["duration_minutes"] == 90
    assert moved["google_synced"] is True
    untouched = client.get(f"/api/visits/{other['id']}").json()
    assert untouched["scheduled_at"] == other["scheduled_at"]

    history = client.get("/api/activities", params={"client_id": person["id"]}).json()
    items = history["items"] if isinstance(history, dict) else history
    assert any("desde Google Calendar" in item["description"] and "11:30" in item["description"] for item in items)

    # Ya está al día: volver a traer no cambia nada.
    assert client.post("/api/google-calendar/pull").json() == {"updated": 0}


def test_crm_change_after_google_wins(client, google):
    _connect(client)
    person, prop = _client(client), _property(client)
    visit = _visit(client, person, prop)
    event_id = f"crmvisita{visit['id']}"
    # Movido en Google ANTES del último cambio del CRM.
    google.move(event_id, _start(), 60, updated=datetime.now(UTC) - timedelta(days=1))
    assert client.post("/api/google-calendar/pull").json() == {"updated": 0}
    assert client.get(f"/api/visits/{visit['id']}").json()["scheduled_at"] == visit["scheduled_at"]


def test_pull_skips_visits_with_pending_changes_and_all_day_events(client, google):
    _connect(client)
    person, prop = _client(client), _property(client)
    pending = _visit(client, person, prop)
    all_day = _visit(client, _client(client, "Bea"), prop, scheduled_at=_at(days=2))
    google.move(f"crmvisita{all_day['id']}", _start(), 60, all_day=True)
    # La última copia a Google falló: lo que vale es el CRM.
    google.move(f"crmvisita{pending['id']}", _start(), 60)
    google.fail_insert = True
    google.events.pop(f"crmvisita{pending['id']}")
    client.patch(f"/api/visits/{pending['id']}", json={"notes": "cambio local"})
    assert client.get(f"/api/visits/{pending['id']}").json()["google_sync_error"]
    google.fail_insert = False

    assert client.post("/api/google-calendar/pull").json() == {"updated": 0}
    assert client.get(f"/api/visits/{all_day['id']}").json()["scheduled_at"] == all_day["scheduled_at"]


def test_pull_clamps_duration_and_ignores_finished_visits(client, google):
    _connect(client)
    person, prop = _client(client), _property(client)
    long_visit = _visit(client, person, prop)
    done = _visit(client, _client(client, "Bea"), prop, scheduled_at=_at(days=2))
    client.patch(f"/api/visits/{done['id']}", json={"status": "realizada"})
    google.move(f"crmvisita{long_visit['id']}", _start(), 600)
    google.move(f"crmvisita{done['id']}", _start(days=4), 60)

    assert client.post("/api/google-calendar/pull").json() == {"updated": 1}
    assert client.get(f"/api/visits/{long_visit['id']}").json()["duration_minutes"] == 480
    assert client.get(f"/api/visits/{done['id']}").json()["scheduled_at"] == done["scheduled_at"]


def test_pull_without_connection_or_with_google_down_returns_zero(client, google):
    assert client.post("/api/google-calendar/pull").json() == {"updated": 0}
    assert google.list_calls == 0
    _connect(client)
    person, prop = _client(client), _property(client)
    visit = _visit(client, person, prop)
    google.move(f"crmvisita{visit['id']}", _start(), 60)
    google.fail_list = True
    assert client.post("/api/google-calendar/pull").json() == {"updated": 0}
    google.fail_list = False
    google.fail_refresh = True
    assert client.post("/api/google-calendar/pull").json() == {"updated": 0}
    assert client.get("/api/google-calendar").json()["status"] == "revocado"


def test_pull_only_touches_own_calendar(client, employee_client, google, employee_user):
    _connect(client)
    person, prop = _client(client), _property(client)
    visit = _visit(client, person, prop)
    google.move(f"crmvisita{visit['id']}", _start(), 60)
    # El empleado no tiene calendario conectado: no trae nada ni toca la visita del admin.
    assert employee_client.post("/api/google-calendar/pull").json() == {"updated": 0}
    assert client.get(f"/api/visits/{visit['id']}").json()["scheduled_at"] == visit["scheduled_at"]


def test_manual_sync_keeps_google_moves(client, google):
    _connect(client)
    person, prop = _client(client), _property(client)
    visit = _visit(client, person, prop)
    event_id = f"crmvisita{visit['id']}"
    google.move(event_id, _start(), 60)
    body = client.post("/api/google-calendar/sync").json()
    assert body["synced"] == 1 and body["failed"] == 0
    assert datetime.fromisoformat(client.get(f"/api/visits/{visit['id']}").json()["scheduled_at"]) == _start()
    assert google.events[event_id]["body"]["start"]["dateTime"].endswith("11:30:00-03:00")


def test_pull_requires_auth(anon_client):
    assert anon_client.post("/api/google-calendar/pull").status_code == 401
