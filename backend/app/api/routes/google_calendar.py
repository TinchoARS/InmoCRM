"""Conexión de cada usuario con su propio Google Calendar.

Flujo: POST /connect devuelve la URL de Google → el usuario da permiso → Google vuelve a la
página del frontend (GOOGLE_REDIRECT_URI) con ?code&state → el frontend llama a POST /callback.
"""

import jwt
from cryptography.fernet import InvalidToken
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import db_session, get_current_user
from app.core.config import settings
from app.models.google_calendar import DEFAULT_REMINDER_MINUTES, GoogleCalendarConnection
from app.models.user import User
from app.schemas.google_calendar import (
    GoogleCalendarStatus,
    GoogleCallbackRequest,
    GoogleConnectResponse,
    GooglePullResult,
    GoogleSettingsUpdate,
    GoogleSyncResult,
)
from app.services.google_calendar import (
    GoogleApi,
    GoogleCalendarError,
    clear_user_events,
    create_state,
    decrypt_token,
    encrypt_token,
    get_connection,
    get_google_api,
    pull_user_changes,
    read_state,
    remove_future_events,
    sync_user_visits,
)

router = APIRouter()

NOT_CONFIGURED = "La conexión con Google Calendar todavía no está configurada en el servidor."


def _status(connection: GoogleCalendarConnection | None) -> GoogleCalendarStatus:
    if connection is None:
        return GoogleCalendarStatus(enabled=settings.google_enabled, connected=False)
    return GoogleCalendarStatus(
        enabled=settings.google_enabled,
        connected=connection.status == "conectado",
        status=connection.status,
        google_email=connection.google_email,
        reminder_minutes=connection.reminder_minutes,
        last_error=connection.last_error,
        connected_at=connection.created_at,
    )


def _require_enabled() -> None:
    if not settings.google_enabled:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=NOT_CONFIGURED)


def _email_from_id_token(id_token: str | None) -> str | None:
    """El id_token llega directo de Google por TLS en el intercambio del código: alcanza con leerlo."""
    if not id_token:
        return None
    try:
        return jwt.decode(id_token, options={"verify_signature": False}).get("email")
    except jwt.InvalidTokenError:
        return None


@router.get("", response_model=GoogleCalendarStatus)
def get_status(db: Session = Depends(db_session), current_user: User = Depends(get_current_user)):
    return _status(get_connection(db, current_user.id))


@router.post("/connect", response_model=GoogleConnectResponse)
def start_connection(
    google: GoogleApi = Depends(get_google_api), current_user: User = Depends(get_current_user)
):
    _require_enabled()
    state, challenge = create_state(current_user)
    return GoogleConnectResponse(authorization_url=google.authorization_url(state, challenge))


@router.post("/callback", response_model=GoogleSyncResult)
def finish_connection(
    payload: GoogleCallbackRequest,
    db: Session = Depends(db_session),
    google: GoogleApi = Depends(get_google_api),
    current_user: User = Depends(get_current_user),
):
    _require_enabled()
    try:
        verifier = read_state(payload.state, current_user)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    try:
        tokens = google.exchange_code(payload.code, verifier)
    except GoogleCalendarError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    scopes = set(tokens.get("scope", "").split())
    if not any(scope.startswith("https://www.googleapis.com/auth/calendar") for scope in scopes):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No diste permiso para el calendario. Volvé a conectar y marcá la casilla de Google Calendar.",
        )
    refresh_token = tokens.get("refresh_token")
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Google no devolvió un acceso permanente. Quitá el acceso del CRM en tu cuenta de Google y volvé a conectar.",
        )

    email = _email_from_id_token(tokens.get("id_token"))
    connection = get_connection(db, current_user.id)
    if connection is None:
        connection = GoogleCalendarConnection(
            user_id=current_user.id, reminder_minutes=list(DEFAULT_REMINDER_MINUTES)
        )
        db.add(connection)
    elif connection.google_email != email:
        # Cambió de cuenta de Google: se limpia el calendario anterior antes de reemplazar
        # las credenciales; si no se puede, al menos se olvidan sus eventos (no se duplican).
        if connection.status == "conectado":
            remove_future_events(db, google, connection)
        clear_user_events(db, current_user.id)
    connection.refresh_token_encrypted = encrypt_token(refresh_token)
    connection.google_email = email
    connection.status = "conectado"
    connection.last_error = None
    db.commit()

    synced, failed = sync_user_visits(db, google, current_user.id)
    db.refresh(connection)
    return GoogleSyncResult(**_status(connection).model_dump(), synced=synced, failed=failed)


@router.patch("", response_model=GoogleSyncResult)
def update_settings(
    payload: GoogleSettingsUpdate,
    db: Session = Depends(db_session),
    google: GoogleApi = Depends(get_google_api),
    current_user: User = Depends(get_current_user),
):
    """Cambia los avisos y los aplica a las próximas visitas ya sincronizadas."""
    connection = get_connection(db, current_user.id)
    if connection is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No tenés Google Calendar conectado")
    connection.reminder_minutes = payload.reminder_minutes
    db.commit()
    synced, failed = sync_user_visits(db, google, current_user.id) if connection.status == "conectado" else (0, 0)
    db.refresh(connection)
    return GoogleSyncResult(**_status(connection).model_dump(), synced=synced, failed=failed)


@router.post("/sync", response_model=GoogleSyncResult)
def sync_now(
    db: Session = Depends(db_session),
    google: GoogleApi = Depends(get_google_api),
    current_user: User = Depends(get_current_user),
):
    """Vuelve a copiar las próximas visitas (por ejemplo, si alguna quedó con error)."""
    _require_enabled()
    connection = get_connection(db, current_user.id)
    if connection is None or connection.status != "conectado":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Conectá tu Google Calendar primero")
    synced, failed = sync_user_visits(db, google, current_user.id)
    db.refresh(connection)
    return GoogleSyncResult(**_status(connection).model_dump(), synced=synced, failed=failed)


@router.post("/pull", response_model=GooglePullResult)
def pull_changes(
    db: Session = Depends(db_session),
    google: GoogleApi = Depends(get_google_api),
    current_user: User = Depends(get_current_user),
) -> GooglePullResult:
    """Trae al CRM las visitas que el usuario movió en su Google Calendar (día, hora o duración).
    La agenda lo llama sola al abrirse: sin credenciales, sin conexión o si Google falla devuelve 0."""
    return GooglePullResult(updated=pull_user_changes(db, google, current_user.id))


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def disconnect(
    db: Session = Depends(db_session),
    google: GoogleApi = Depends(get_google_api),
    current_user: User = Depends(get_current_user),
) -> None:
    """Saca del calendario los eventos de visitas futuras, revoca el permiso y borra la conexión.
    Los eventos de visitas pasadas quedan en Google como registro. Si Google no confirma que
    quitó el permiso, responde 502 y la conexión queda para poder reintentar."""
    connection = get_connection(db, current_user.id)
    if connection is None:
        return
    if settings.google_enabled and connection.status == "conectado":
        remove_future_events(db, google, connection)
        try:
            refresh_token = decrypt_token(connection.refresh_token_encrypted)
        except InvalidToken:
            refresh_token = None  # ilegible: no hay nada que revocar
        if refresh_token:
            try:
                google.revoke(refresh_token)
            except GoogleCalendarError as exc:
                db.commit()
                raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    clear_user_events(db, current_user.id)
    db.delete(connection)
    db.commit()
