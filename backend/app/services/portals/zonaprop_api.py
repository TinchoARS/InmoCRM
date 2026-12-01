"""Cliente HTTP de la API de Zonaprop ("Open" de Grupo QuintoAndar / Navent, Argentina).

- Autenticación OAuth2 client_credentials: el token se guarda en memoria hasta que vence.
- Los catálogos (tipos de propiedad, características, operaciones, planes, ubicaciones) cambian
  muy poco: se guardan en memoria unas horas.
- Ningún secreto se escribe en los logs.
"""

import logging
import threading
from datetime import date, datetime, timedelta, timezone
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)
# El login de Zonaprop lleva client_secret en la URL y httpx registra cada URL en INFO.
logging.getLogger("httpx").setLevel(logging.WARNING)

BASE_URLS = {
    "sandbox": "https://api-zp-sandbox-open.navent.com",
    "production": "https://api-zp-open.navent.com",
}
# Script del botón "Login" con que la inmobiliaria autoriza al CRM (Argentina).
LOGIN_SCRIPT_URL = "https://login-open.navent.com/{integrator}/{agency}.js"
CATALOG_TTL = timedelta(hours=12)
TOKEN_MARGIN = timedelta(seconds=60)
LEADS_PAGE_SIZE = 100

CONNECTION_ERROR = "No se pudo conectar con Zonaprop. Probá más tarde."


class PortalError(Exception):
    """Error al hablar con un portal. `messages` trae los errores del portal ya normalizados."""

    def __init__(
        self,
        message: str,
        *,
        messages: list[dict[str, Any]] | None = None,
        not_found: bool = False,
        unauthorized: bool = False,
    ):
        super().__init__(message)
        self.messages = messages or []
        self.not_found = not_found
        self.unauthorized = unauthorized


def portal_messages(body: Any) -> list[dict[str, Any]]:
    """Errores, advertencias e información de una respuesta de aviso, como {type, code, text}."""
    if not isinstance(body, dict):
        return []
    out: list[dict[str, Any]] = []
    for key, kind in (("errors", "error"), ("errores", "error"), ("warnings", "warning"),
                      ("notificaciones", "warning"), ("informacion", "info")):
        for item in body.get(key) or []:
            if isinstance(item, dict):
                out.append({
                    "type": kind,
                    "code": item.get("messageCode"),
                    "text": str(item.get("messageText") or item.get("messageCode") or "Sin detalle"),
                })
    return out


class ZonapropApi:
    def __init__(self, timeout: float = 20.0):
        self._timeout = timeout
        self._token: str | None = None
        self._token_expires = datetime.min.replace(tzinfo=timezone.utc)
        self._cache: dict[str, tuple[datetime, Any]] = {}
        self._lock = threading.Lock()

    # -- HTTP ----------------------------------------------------------------------------------

    @property
    def base_url(self) -> str:
        return BASE_URLS[settings.zonaprop_environment]

    def _send(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        headers = {"User-Agent": settings.zonaprop_user_agent, "Accept": "application/json"}
        headers.update(kwargs.pop("headers", {}))
        try:
            with httpx.Client(timeout=self._timeout) as http:
                return http.request(method, self.base_url + path, headers=headers, **kwargs)
        except httpx.HTTPError as exc:
            raise PortalError(CONNECTION_ERROR) from exc

    def _access_token(self) -> str:
        with self._lock:
            now = datetime.now(timezone.utc)
            if self._token and now < self._token_expires - TOKEN_MARGIN:
                return self._token
            response = self._send(
                "POST",
                "/v1/application/login",
                params={
                    "grant_type": "client_credentials",
                    "client_id": settings.zonaprop_client_id,
                    "client_secret": settings.zonaprop_client_secret,
                },
            )
            if response.status_code >= 400:
                logger.warning("Zonaprop rechazó el login: %s", response.status_code)
                raise PortalError(
                    "Zonaprop rechazó las credenciales del CRM. Revisá ZONAPROP_CLIENT_ID y ZONAPROP_CLIENT_SECRET.",
                    unauthorized=True,
                )
            body = response.json()
            # La guía muestra access_token/expires_in; la especificación, value/expiresIn.
            token = body.get("access_token") or body.get("value")
            expires_in = body.get("expires_in") or body.get("expiresIn") or 3600
            if not token:
                raise PortalError("Zonaprop no devolvió un token de acceso.")
            self._token = str(token)
            self._token_expires = now + timedelta(seconds=int(expires_in))
            return self._token

    def _request(self, method: str, path: str, action: str, **kwargs: Any) -> Any:
        """Devuelve el JSON de la respuesta (None si vino vacía). Reintenta una vez si el token venció."""
        for attempt in range(2):
            token = self._access_token()
            response = self._send(method, path, headers={"Authorization": f"Bearer {token}"}, **kwargs)
            if response.status_code == 401 and attempt == 0:
                with self._lock:
                    self._token = None
                continue
            break
        if response.status_code == 204 or not response.content:
            if response.status_code < 400:
                return None
        try:
            body = response.json()
        except ValueError:
            body = None
        if response.status_code < 400:
            return body
        raise self._fail(response.status_code, body, action)

    @staticmethod
    def _fail(status_code: int, body: Any, action: str) -> PortalError:
        messages = portal_messages(body)
        logger.warning("Zonaprop %s falló: %s %s", action, status_code, [m.get("code") for m in messages])
        if status_code in (401, 403):
            return PortalError(
                "Zonaprop no autorizó la operación: revisá que la inmobiliaria haya asociado el CRM.",
                messages=messages,
                unauthorized=True,
            )
        if status_code == 404:
            return PortalError("Zonaprop no encontró el aviso o la inmobiliaria.", messages=messages, not_found=True)
        if status_code == 429:
            return PortalError("Zonaprop está limitando las consultas. Probá en unos minutos.", messages=messages)
        first_error = next((m["text"] for m in messages if m["type"] == "error"), None)
        detail = f": {first_error}" if first_error else f" ({status_code})"
        return PortalError(f"Zonaprop respondió un error al {action}{detail}", messages=messages)

    def _cached(self, key: str, loader) -> Any:
        now = datetime.now(timezone.utc)
        cached = self._cache.get(key)
        if cached and now - cached[0] < CATALOG_TTL:
            return cached[1]
        value = loader()
        self._cache[key] = (now, value)
        return value

    # -- Catálogos -----------------------------------------------------------------------------

    def property_types(self) -> list[dict[str, Any]]:
        return self._cached(
            "tipos", lambda: self._request("GET", "/v1/tipopropiedades", "leer los tipos de propiedad") or []
        )

    def characteristics(self, property_type_id: str) -> list[dict[str, Any]]:
        return self._cached(
            f"caracteristicas:{property_type_id}",
            lambda: self._request(
                "GET", f"/v1/tipopropiedades/{property_type_id}/caracteristicas", "leer las características"
            )
            or [],
        )

    def operations(self) -> list[str]:
        rows = self._cached("operaciones", lambda: self._request("GET", "/v1/operaciones", "leer las operaciones") or [])
        return [str(row.get("operacion")) for row in rows if isinstance(row, dict) and row.get("operacion")]

    def plans(self) -> list[str]:
        rows = self._cached(
            "planes", lambda: self._request("GET", "/v1/publicacion/planes", "leer los planes") or []
        )
        return [str(row.get("nombre")) for row in rows if isinstance(row, dict) and row.get("nombre")]

    def locations(self, parent_id: str | None = None) -> list[dict[str, Any]]:
        path = f"/v1/ubicaciones/{parent_id}" if parent_id else "/v1/ubicaciones"
        rows = self._cached(f"ubicaciones:{parent_id or ''}", lambda: self._request("GET", path, "leer las ubicaciones"))
        rows = rows if isinstance(rows, list) else [rows] if isinstance(rows, dict) else []
        # Según el nivel, la API devuelve los hijos o el padre con sus `localidades`.
        if parent_id and len(rows) == 1 and str(rows[0].get("id")) == parent_id and rows[0].get("localidades"):
            rows = rows[0]["localidades"]
        return [row for row in rows if isinstance(row, dict) and row.get("id")]

    def locations_at(self, latitude: float, longitude: float) -> list[dict[str, Any]]:
        rows = self._request(
            "GET",
            f"/v1/ubicaciones/latitud/{latitude}/longitud/{longitude}/countrycode/AR",
            "buscar la ubicación",
        )
        return [row for row in rows or [] if isinstance(row, dict) and row.get("id")]

    # -- Inmobiliarias -------------------------------------------------------------------------

    def agencies(self) -> list[dict[str, Any]]:
        """Inmobiliarias que autorizaron al CRM."""
        body = self._request(
            "GET", "/v1/inmobiliarias", "leer las inmobiliarias", params={"pageable.size": 100}
        )
        return list((body or {}).get("content") or []) if isinstance(body, dict) else list(body or [])

    def availability(self, agency_code: str) -> dict[str, int]:
        """Avisos disponibles por plan: {plan: cantidad}."""
        body = self._request("GET", f"/v1/inmobiliarias/{agency_code}/disponibilidad", "leer los créditos") or {}
        return {
            str(row.get("planDePublicacion")): int(row.get("cantidadDisponible") or 0)
            for row in body.get("disponibles") or []
            if isinstance(row, dict) and row.get("planDePublicacion")
        }

    # -- Avisos --------------------------------------------------------------------------------

    def upsert_listing(self, agency_code: str, listing_code: str, body: dict[str, Any]) -> dict[str, Any]:
        return self._request(
            "PUT", f"/v1/inmobiliarias/{agency_code}/avisos/{listing_code}", "publicar el aviso", json=body
        ) or {}

    def unpublish_listing(self, agency_code: str, listing_code: str) -> dict[str, Any]:
        body = self._request(
            "DELETE", f"/v1/inmobiliarias/{agency_code}/avisos/{listing_code}", "despublicar el aviso"
        )
        # La API responde una lista con un resultado.
        if isinstance(body, list):
            return body[0] if body else {}
        return body or {}

    def listing_status(self, agency_code: str, listing_code: str) -> dict[str, Any] | None:
        return self._request(
            "GET", f"/v1/inmobiliarias/{agency_code}/avisos/{listing_code}/status", "consultar el aviso"
        )

    # -- Consultas -----------------------------------------------------------------------------

    def messages(self, agency_code: str, since: date, page: int) -> dict[str, Any] | None:
        return self._request(
            "GET",
            f"/v2/inmobiliarias/{agency_code}/mensajes",
            "leer las consultas",
            params={"fromDate": since.strftime("%Y%m%d"), "pageable.page": page, "pageable.size": LEADS_PAGE_SIZE},
        )

    # -- Callbacks -----------------------------------------------------------------------------

    def configure_callbacks(self, url: str, secret: str, events: list[str]) -> None:
        self._request(
            "PUT",
            "/v1/configuracion/callbacks",
            "configurar los callbacks",
            json={
                "url": url,
                "authorizationHeaderKey": "Authorization",
                "authorizationHeaderValue": secret,
                "lenguajeCallbackBody": "ES",
            },
        )
        for event in events:
            self._request("PUT", f"/v1/configuracion/callbacks/{event}", "suscribir el callback")


_api = ZonapropApi()


def get_zonaprop_api() -> ZonapropApi:
    """Una sola instancia: comparte el token y los catálogos en memoria."""
    return _api


def login_script_url(agency_code: str | None) -> str | None:
    if not (settings.zonaprop_integrator and agency_code):
        return None
    return LOGIN_SCRIPT_URL.format(integrator=settings.zonaprop_integrator, agency=agency_code)
