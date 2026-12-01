"""Sincronización de visitas con el Google Calendar personal de cada usuario.

Cada visita programada del responsable es un evento en su calendario, con los avisos que eligió.
El CRM copia todo a Google (alta, cambios, cancelación). De vuelta solo se trae una cosa: si el
usuario mueve el evento en Google (día, hora o duración), la visita se reprograma en el CRM
(`pull_user_changes`, que la agenda llama al abrirse).
Un fallo de Google nunca hace fallar la operación del CRM: queda en `visit.google_sync_error`.
"""

import base64
import hashlib
import logging
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

import httpx
import jwt
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.crm import Visit
from app.models.google_calendar import GoogleCalendarConnection, GooglePendingDeletion
from app.models.user import User
from app.services.crm import LOCAL_TZ, as_utc, client_name, local_text, log_activity

logger = logging.getLogger(__name__)

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/{calendar_id}/events"
TIMEZONE = "America/Argentina/Buenos_Aires"
STATE_PURPOSE = "google_calendar"
STATE_TTL = timedelta(minutes=15)
REVOKED_MESSAGE = "Google rechazó el acceso: volvé a conectar tu calendario."
# Al traer cambios de Google se miran las visitas desde una semana atrás.
PULL_LOOKBACK = timedelta(days=7)
PULL_MAX_PAGES = 10
MIN_DURATION, MAX_DURATION = 15, 480  # mismos límites que el esquema de la visita


class GoogleCalendarError(Exception):
    """Error de Google. `revoked`: el usuario quitó el acceso o el permiso venció."""

    def __init__(self, message: str, *, revoked: bool = False, not_found: bool = False, conflict: bool = False):
        super().__init__(message)
        self.revoked = revoked
        self.not_found = not_found
        self.conflict = conflict


# --- Cifrado del refresh token y `state` del flujo OAuth ---------------------------------


def _derived_key(label: str) -> bytes:
    return hashlib.sha256(f"{label}:{settings.secret_key}".encode()).digest()


def _fernet() -> Fernet:
    key = settings.google_token_key or base64.urlsafe_b64encode(_derived_key("google-token")).decode()
    return Fernet(key)


def encrypt_token(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt_token(value: str) -> str:
    return _fernet().decrypt(value.encode()).decode()


def create_state(user: User) -> tuple[str, str]:
    """Devuelve (state, code_challenge). El verificador PKCE viaja cifrado dentro del state,
    firmado con una clave distinta a la de los tokens de sesión (no sirve como token del CRM)."""
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    payload = {
        "sub": str(user.id),
        "purpose": STATE_PURPOSE,
        "cv": encrypt_token(verifier),
        "exp": datetime.now(UTC) + STATE_TTL,
    }
    return jwt.encode(payload, _derived_key("google-oauth-state"), algorithm="HS256"), challenge


def read_state(state: str, user: User) -> str:
    """Valida el state y devuelve el verificador PKCE. ValueError si no corresponde."""
    try:
        payload = jwt.decode(
            state, _derived_key("google-oauth-state"), algorithms=["HS256"], options={"require": ["sub", "exp"]}
        )
        verifier = decrypt_token(payload["cv"])
    except (jwt.InvalidTokenError, InvalidToken, KeyError) as exc:
        raise ValueError("El enlace de conexión venció o no es válido. Probá de nuevo.") from exc
    if payload.get("purpose") != STATE_PURPOSE or payload["sub"] != str(user.id):
        raise ValueError("El enlace de conexión es de otro usuario.")
    return verifier


# --- Cliente HTTP de Google (se reemplaza por uno falso en los tests) -----------------------


class GoogleApi:
    def __init__(self, timeout: float = 10.0):
        self._timeout = timeout

    def _request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        try:
            with httpx.Client(timeout=self._timeout) as http:
                return http.request(method, url, **kwargs)
        except httpx.HTTPError as exc:
            raise GoogleCalendarError("No se pudo conectar con Google. Probá más tarde.") from exc

    @staticmethod
    def _fail(response: httpx.Response, action: str) -> GoogleCalendarError:
        try:
            body = response.json()
        except ValueError:
            body = {}
        error = body.get("error")
        code = error if isinstance(error, str) else (error or {}).get("status", "")
        logger.warning("Google %s falló: %s %s", action, response.status_code, body)
        if code == "invalid_grant" or response.status_code == 401:
            return GoogleCalendarError(REVOKED_MESSAGE, revoked=True)
        if response.status_code in (404, 410):
            return GoogleCalendarError("El evento ya no existe en Google Calendar.", not_found=True)
        if response.status_code == 409:
            return GoogleCalendarError("El evento ya existe en Google Calendar.", conflict=True)
        return GoogleCalendarError(f"Google Calendar respondió un error ({response.status_code}) al {action}.")

    def authorization_url(self, state: str, code_challenge: str) -> str:
        params = {
            "client_id": settings.google_client_id,
            "redirect_uri": settings.google_redirect_uri,
            "response_type": "code",
            "scope": settings.google_scopes,
            "access_type": "offline",
            # Fuerza el refresh token también si el usuario ya había dado permiso antes.
            "prompt": "consent",
            "include_granted_scopes": "true",
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        return f"{AUTH_URL}?{urlencode(params)}"

    def exchange_code(self, code: str, code_verifier: str) -> dict[str, Any]:
        response = self._request(
            "POST",
            TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": settings.google_redirect_uri,
                "grant_type": "authorization_code",
                "code_verifier": code_verifier,
            },
        )
        if response.status_code != 200:
            raise self._fail(response, "conectar la cuenta")
        return response.json()

    def refresh_access_token(self, refresh_token: str) -> str:
        response = self._request(
            "POST",
            TOKEN_URL,
            data={
                "refresh_token": refresh_token,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "grant_type": "refresh_token",
            },
        )
        if response.status_code != 200:
            raise self._fail(response, "renovar el acceso")
        return response.json()["access_token"]

    def insert_event(self, access_token: str, calendar_id: str, body: dict[str, Any]) -> str:
        response = self._request(
            "POST",
            EVENTS_URL.format(calendar_id=calendar_id),
            params={"sendUpdates": "none"},
            headers={"Authorization": f"Bearer {access_token}"},
            json=body,
        )
        if response.status_code not in (200, 201):
            raise self._fail(response, "crear el evento")
        return response.json()["id"]

    def update_event(self, access_token: str, calendar_id: str, event_id: str, body: dict[str, Any]) -> None:
        response = self._request(
            "PATCH",
            f"{EVENTS_URL.format(calendar_id=calendar_id)}/{event_id}",
            params={"sendUpdates": "none"},
            headers={"Authorization": f"Bearer {access_token}"},
            json=body,
        )
        if response.status_code != 200:
            raise self._fail(response, "actualizar el evento")

    def delete_event(self, access_token: str, calendar_id: str, event_id: str) -> None:
        response = self._request(
            "DELETE",
            f"{EVENTS_URL.format(calendar_id=calendar_id)}/{event_id}",
            params={"sendUpdates": "none"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        # Ya borrado desde Google: no es un error.
        if response.status_code not in (200, 204, 404, 410):
            raise self._fail(response, "borrar el evento")

    def list_events(
        self, access_token: str, calendar_id: str, *, time_min: datetime, page_token: str | None = None
    ) -> dict[str, Any]:
        """Una página de eventos que terminan después de `time_min`, solo con los campos que se usan."""
        params: dict[str, Any] = {
            "timeMin": time_min.astimezone(UTC).isoformat(),
            "singleEvents": "false",
            "maxResults": 250,
            "fields": "items(id,status,start,end,updated),nextPageToken",
        }
        if page_token:
            params["pageToken"] = page_token
        response = self._request(
            "GET",
            EVENTS_URL.format(calendar_id=calendar_id),
            params=params,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if response.status_code != 200:
            raise self._fail(response, "leer los eventos")
        return response.json()

    def revoke(self, token: str) -> None:
        """400 = el token ya no vale (se revocó antes): cuenta como hecho."""
        response = self._request("POST", REVOKE_URL, data={"token": token})
        if response.status_code not in (200, 400):
            raise GoogleCalendarError("No se pudo quitar el permiso en Google. Probá de nuevo en un rato.")


def get_google_api() -> GoogleApi:
    return GoogleApi()


# --- Sincronización ------------------------------------------------------------------------


def get_connection(db: Session, user_id: int | None) -> GoogleCalendarConnection | None:
    if user_id is None:
        return None
    return db.scalar(select(GoogleCalendarConnection).where(GoogleCalendarConnection.user_id == user_id))


def event_body(visit: Visit, reminder_minutes: list[int]) -> dict[str, Any]:
    start = as_utc(visit.scheduled_at).astimezone(LOCAL_TZ)
    end = start + timedelta(minutes=visit.duration_minutes)
    client = visit.client
    item = visit.property
    lines = [f"Cliente: {client_name(client)}", f"Teléfono: {client.phone}"]
    if visit.notes:
        lines.append(f"Notas: {visit.notes}")
    lines.append(f"Ver en el CRM: {settings.frontend_url.rstrip('/')}/dashboard/clientes/{client.id}")
    return {
        "summary": f"Visita: {client_name(client)} · {item.address}",
        "location": f"{item.address}, {item.city}" if item.city else item.address,
        "description": "\n".join(lines),
        "start": {"dateTime": start.isoformat(), "timeZone": TIMEZONE},
        "end": {"dateTime": end.isoformat(), "timeZone": TIMEZONE},
        "reminders": {
            "useDefault": False,
            "overrides": [{"method": "popup", "minutes": minutes} for minutes in reminder_minutes],
        },
        "extendedProperties": {"private": {"crmVisitId": str(visit.id)}},
    }


class CalendarSession:
    """Acceso al calendario de una conexión: renueva el access token una sola vez."""

    def __init__(self, db: Session, api: GoogleApi, connection: GoogleCalendarConnection):
        self.db = db
        self.api = api
        self.connection = connection
        self._access_token: str | None = None

    def access_token(self) -> str:
        if self._access_token is None:
            try:
                refresh_token = decrypt_token(self.connection.refresh_token_encrypted)
            except InvalidToken as exc:
                self._mark_revoked("No se pudo leer el acceso guardado: volvé a conectar tu calendario.")
                raise GoogleCalendarError(self.connection.last_error or REVOKED_MESSAGE, revoked=True) from exc
            try:
                self._access_token = self.api.refresh_access_token(refresh_token)
            except GoogleCalendarError as exc:
                if exc.revoked:
                    self._mark_revoked(str(exc))
                raise
        return self._access_token

    def _mark_revoked(self, message: str) -> None:
        self.connection.status = "revocado"
        self.connection.last_error = message

    def upsert(self, visit: Visit) -> None:
        body = event_body(visit, self.connection.reminder_minutes)
        calendar_id = self.connection.calendar_id
        if visit.google_event_id and visit.google_event_owner_id == self.connection.user_id:
            try:
                self.api.update_event(self.access_token(), calendar_id, visit.google_event_id, body)
                return
            except GoogleCalendarError as exc:
                # Lo borraron a mano en Google: se vuelve a crear.
                if not exc.not_found:
                    raise
        # Id fijo por visita: si dos pedidos crean a la vez, o el evento existió y se borró,
        # Google responde 409 y se actualiza (y reactiva) el mismo evento en vez de duplicarlo.
        event_id = visit_event_id(visit)
        try:
            self.api.insert_event(self.access_token(), calendar_id, {**body, "id": event_id})
        except GoogleCalendarError as exc:
            if not exc.conflict:
                raise
            self.api.update_event(self.access_token(), calendar_id, event_id, {**body, "status": "confirmed"})
        visit.google_event_id = event_id
        visit.google_event_owner_id = self.connection.user_id

    def delete(self, event_id: str) -> None:
        self.api.delete_event(self.access_token(), self.connection.calendar_id, event_id)


def visit_event_id(visit: Visit) -> str:
    """Id de evento de Google para la visita (base32hex: letras a-v y dígitos)."""
    return f"crmvisita{visit.id}"


def _active_session(
    db: Session, api: GoogleApi, user_id: int | None, cache: dict[int, CalendarSession | None]
) -> CalendarSession | None:
    if user_id is None:
        return None
    if user_id not in cache:
        connection = get_connection(db, user_id)
        cache[user_id] = (
            CalendarSession(db, api, connection) if connection and connection.status == "conectado" else None
        )
    return cache[user_id]


def _queue_deletion(db: Session, user_id: int | None, event_id: str) -> None:
    """Guarda un borrado que no se pudo hacer ahora: se reintenta al sincronizar o reconectar."""
    if user_id is not None and get_connection(db, user_id) is not None:
        db.add(GooglePendingDeletion(user_id=user_id, event_id=event_id))


def _delete_or_queue(
    db: Session, api: GoogleApi, user_id: int | None, event_id: str, cache: dict[int, CalendarSession | None]
) -> None:
    owner = _active_session(db, api, user_id, cache)
    if owner is None:
        _queue_deletion(db, user_id, event_id)  # p. ej. acceso revocado: se borra al reconectar
        return
    try:
        owner.delete(event_id)
    except GoogleCalendarError:
        _queue_deletion(db, user_id, event_id)
        raise


def _apply(db: Session, api: GoogleApi, visit: Visit, cache: dict[int, CalendarSession | None]) -> None:
    """Deja el evento de la visita como corresponde. Puede lanzar GoogleCalendarError."""
    assignee = visit.assigned_to
    # A un usuario desactivado no se le escribe nada más (sí se limpian sus eventos).
    wants_event = visit.status == "programada" and assignee is not None and assignee.is_active
    target = _active_session(db, api, visit.assigned_to_id, cache) if wants_event else None
    assignee_connection = get_connection(db, visit.assigned_to_id) if wants_event and target is None else None
    waiting_reconnect = assignee_connection is not None and assignee_connection.status == "revocado"

    if visit.google_event_id:
        same_owner = visit.google_event_owner_id == visit.assigned_to_id
        if same_owner and visit.status in ("realizada", "no_asistio"):
            return  # Ya pasó: el evento queda en el calendario como registro.
        keep = same_owner and (target is not None or waiting_reconnect)
        if not keep:
            event_id, owner_id = visit.google_event_id, visit.google_event_owner_id
            visit.google_event_id = None
            visit.google_event_owner_id = None
            _delete_or_queue(db, api, owner_id, event_id, cache)

    if waiting_reconnect:
        # Se conserva el evento: al reconectar se actualiza en vez de duplicarse.
        raise GoogleCalendarError(assignee_connection.last_error or REVOKED_MESSAGE, revoked=True)
    if target is not None:
        target.upsert(visit)


def sync_visit(db: Session, api: GoogleApi, visit: Visit, cache: dict | None = None, *, commit: bool = True) -> None:
    """Llamar después de guardar la visita. Nunca lanza: el error queda en la visita."""
    if not settings.google_enabled:
        return
    cache = {} if cache is None else cache
    try:
        _apply(db, api, visit, cache)
        visit.google_sync_error = None
    except GoogleCalendarError as exc:
        visit.google_sync_error = str(exc)
    except Exception:  # noqa: BLE001 - Google nunca rompe la agenda
        logger.exception("Error inesperado sincronizando la visita %s", visit.id)
        visit.google_sync_error = "No se pudo sincronizar con Google Calendar."
    if commit:
        db.commit()


def remove_visit_event(
    db: Session, api: GoogleApi, visit: Visit, cache: dict[int, CalendarSession | None] | None = None
) -> None:
    """Antes de borrar una visita: saca su evento de Google; si no se puede, queda en la cola."""
    if not settings.google_enabled or not visit.google_event_id:
        return
    try:
        _delete_or_queue(db, api, visit.google_event_owner_id, visit.google_event_id, {} if cache is None else cache)
    except GoogleCalendarError:
        logger.warning("No se pudo borrar de Google el evento de la visita %s; queda pendiente", visit.id)


def remove_events_where(db: Session, api: GoogleApi, *conditions: Any) -> None:
    """Antes de un borrado en cascada (cliente o propiedad): saca los eventos de sus visitas."""
    if not settings.google_enabled:
        return
    cache: dict[int, CalendarSession | None] = {}
    for visit in db.scalars(select(Visit).where(Visit.google_event_id.is_not(None), *conditions)).unique():
        remove_visit_event(db, api, visit, cache)


def visits_to_reconcile(db: Session, user_id: int) -> list[Visit]:
    """Las próximas visitas programadas del usuario y las que tienen un evento suyo que ya no
    corresponde (canceladas o reasignadas cuyo borrado falló)."""
    since = datetime.now(UTC) - timedelta(days=1)
    upcoming = (Visit.assigned_to_id == user_id) & (Visit.status == "programada") & (Visit.scheduled_at >= since)
    stale = (Visit.google_event_owner_id == user_id) & (
        (Visit.status == "cancelada") | (Visit.assigned_to_id.is_(None)) | (Visit.assigned_to_id != user_id)
    )
    return list(db.scalars(select(Visit).where(upcoming | stale).order_by(Visit.scheduled_at, Visit.id)).unique())


def _flush_pending_deletions(db: Session, session: CalendarSession) -> int:
    failed = 0
    pending = db.scalars(
        select(GooglePendingDeletion).where(GooglePendingDeletion.user_id == session.connection.user_id)
    ).all()
    for item in pending:
        try:
            session.delete(item.event_id)
            db.delete(item)
        except GoogleCalendarError:
            failed += 1
    return failed


def _google_time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return as_utc(datetime.fromisoformat(value.replace("Z", "+00:00")))
    except ValueError:
        return None


def _apply_google_move(db: Session, visit: Visit, event: dict[str, Any], user: User | None) -> bool:
    """Reprograma la visita si el evento se movió en Google después del último cambio en el CRM."""
    # Los eventos de "todo el día" no tienen hora: se ignoran.
    start = _google_time((event.get("start") or {}).get("dateTime"))
    end = _google_time((event.get("end") or {}).get("dateTime"))
    if start is None or end is None or end <= start:
        return False
    changed_at = _google_time(event.get("updated"))
    if changed_at is not None and changed_at < as_utc(visit.updated_at):
        return False  # el CRM cambió después: manda el CRM
    duration = min(max(int((end - start).total_seconds() // 60), MIN_DURATION), MAX_DURATION)

    changes: list[str] = []
    if start != as_utc(visit.scheduled_at):
        changes.append(f"reprogramada para el {local_text(start)}")
    if duration != visit.duration_minutes:
        changes.append(f"duración {visit.duration_minutes} → {duration} min")
    if not changes:
        return False
    visit.scheduled_at = start
    visit.duration_minutes = duration
    log_activity(
        db,
        kind="visita_actualizada",
        description=(
            f"Visita de {client_name(visit.client)} a {visit.property.address}: "
            f"{'; '.join(changes)} (desde Google Calendar)."
        ),
        user=user,
        client=visit.client,
        property=visit.property,
    )
    return True


def pull_user_changes(db: Session, api: GoogleApi, user_id: int) -> int:
    """Trae al CRM las visitas que el usuario movió en su Google Calendar. Devuelve cuántas cambiaron.

    Solo mira sus visitas programadas con evento propio y sin cambios pendientes de copiar a Google
    (si la última copia falló, la versión del CRM es la buena). Nunca lanza: si Google falla, 0."""
    if not settings.google_enabled:
        return 0
    session = _active_session(db, api, user_id, {})
    if session is None:
        return 0
    since = datetime.now(UTC) - PULL_LOOKBACK
    visits = {
        visit.google_event_id: visit
        for visit in db.scalars(
            select(Visit).where(
                Visit.google_event_owner_id == user_id,
                Visit.assigned_to_id == user_id,
                Visit.status == "programada",
                Visit.google_event_id.is_not(None),
                Visit.google_sync_error.is_(None),
                Visit.scheduled_at >= since,
            )
        ).unique()
    }
    if not visits:
        return 0
    user = db.get(User, user_id)
    updated = 0
    try:
        page_token = None
        for _ in range(PULL_MAX_PAGES):
            page = api.list_events(
                session.access_token(), session.connection.calendar_id, time_min=since, page_token=page_token
            )
            for event in page.get("items", []):
                visit = visits.get(event.get("id"))
                if visit is not None and event.get("status") != "cancelled":
                    updated += _apply_google_move(db, visit, event, user)
            page_token = page.get("nextPageToken")
            if not page_token:
                break
    except GoogleCalendarError as exc:
        logger.warning("No se pudieron traer los cambios de Google del usuario %s: %s", user_id, exc)
    except Exception:  # noqa: BLE001 - Google nunca rompe la agenda
        logger.exception("Error inesperado trayendo los cambios de Google del usuario %s", user_id)
    # Guarda lo que se alcanzó a traer y, si Google rechazó el acceso, el estado "revocado".
    db.commit()
    return updated


def sync_user_visits(db: Session, api: GoogleApi, user_id: int) -> tuple[int, int]:
    """Concilia el calendario del usuario con el CRM. Devuelve (visitas sincronizadas, errores).
    Primero trae lo que se movió en Google, para no pisarlo con la versión anterior del CRM."""
    pull_user_changes(db, api, user_id)
    cache: dict[int, CalendarSession | None] = {}
    synced = failed = 0
    session = _active_session(db, api, user_id, cache)
    if session is not None:
        failed += _flush_pending_deletions(db, session)
    for visit in visits_to_reconcile(db, user_id):
        sync_visit(db, api, visit, cache, commit=False)
        if visit.google_sync_error:
            failed += 1
        elif visit.status == "programada" and visit.assigned_to_id == user_id:
            synced += 1
    db.commit()
    return synced, failed


def clear_user_events(db: Session, user_id: int) -> None:
    """Olvida los eventos de un usuario (cambio de cuenta o desconexión)."""
    for visit in db.scalars(select(Visit).where(Visit.google_event_owner_id == user_id)).unique():
        visit.google_event_id = None
        visit.google_event_owner_id = None
        visit.google_sync_error = None
    for item in db.scalars(select(GooglePendingDeletion).where(GooglePendingDeletion.user_id == user_id)).all():
        db.delete(item)


def remove_future_events(db: Session, api: GoogleApi, connection: GoogleCalendarConnection) -> None:
    """Best effort: saca del calendario los eventos de visitas futuras y los borrados pendientes.
    Un fallo en uno no corta el resto."""
    session = CalendarSession(db, api, connection)
    now = datetime.now(UTC)
    event_ids = [
        visit.google_event_id
        for visit in db.scalars(select(Visit).where(Visit.google_event_owner_id == connection.user_id)).unique()
        if visit.google_event_id and as_utc(visit.scheduled_at) >= now
    ]
    event_ids += db.scalars(
        select(GooglePendingDeletion.event_id).where(GooglePendingDeletion.user_id == connection.user_id)
    ).all()
    for event_id in event_ids:
        try:
            session.delete(event_id)
        except GoogleCalendarError as exc:
            logger.warning("No se pudo borrar el evento %s de Google: %s", event_id, exc)
            if exc.revoked:
                return
