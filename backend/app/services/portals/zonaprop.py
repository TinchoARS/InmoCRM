"""Publicación de propiedades en Zonaprop y lectura de sus consultas.

El aviso se arma con los datos de la propiedad más lo que el portal identifica con ids propios
(tipo de propiedad, ubicación y plan), que el usuario elige de los catálogos de Zonaprop."""

import ipaddress
import logging
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.portal import PortalAccount, PortalPublication
from app.models.property import Property
from app.services.portals.leads import IncomingLead, import_lead
from app.services.portals.zonaprop_api import LEADS_PAGE_SIZE, PortalError, ZonapropApi, portal_messages
from app.services.storage import Storage

logger = logging.getLogger(__name__)

PORTAL = "zonaprop"
MIN_DESCRIPTION = 50
MAX_TITLE = 80
LEADS_THROTTLE = timedelta(minutes=2)
LEADS_FIRST_SYNC = timedelta(days=30)
LEADS_MAX_PAGES = 10
PUBLISHABLE_STATUSES = ("disponible", "reservada")

TYPE_NAMES = {
    "departamento": "Departamento",
    "casa": "Casa",
    "ph": "PH",
    "terreno": "Terreno",
    "local": "Local",
    "oficina": "Oficina",
}
OPERATION_NAMES = {"venta": "en venta", "alquiler": "en alquiler", "alquiler_temporal": "en alquiler temporario"}
OPERATIONS = {"venta": "VENTA", "alquiler": "ALQUILER", "alquiler_temporal": "ALQUILER_TEMPORARIO"}

# Campo de la propiedad → id de característica de Zonaprop (los mismos en todos los países de la
# plataforma) y palabras para buscarla en el catálogo si el tipo de propiedad usa otro id.
FEATURES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("rooms", "CFT1", ("AMBIENTE",)),
    ("bedrooms", "CFT2", ("DORMITORIO", "QUARTO", "RECAMARA")),
    ("bathrooms", "CFT3", ("BANO", "BANHEIRO")),
    ("age_years", "CFT5", ("ANTIGUEDAD", "IDADE")),
    ("expenses", "CFT6", ("EXPENSA", "CONDOMINIO")),
    ("garages", "CFT7", ("COCHERA", "GARAGE", "VAGA")),
    ("area_m2", "CFT100", ("SUPERFICIE_TOTAL", "AREA_TOTAL")),
    ("covered_area_m2", "CFT101", ("SUPERFICIE_CUBIERTA", "AREA_UTIL")),
)
STATUS_MAP = {"ONLINE": "online", "OFFLINE": "offline", "EN_ESPERA": "procesando", "PROCESADO": "procesando"}
# Estados en que el aviso existe en Zonaprop (ya usa un aviso del plan y se puede ver o se va a ver).
LIVE_STATUSES = ("online", "procesando")


class NoCreditsError(PortalError):
    """No quedan avisos disponibles del plan elegido."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _plain(value: str) -> str:
    text = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Z0-9]+", "_", text.upper())


def _number(value: float | int) -> str:
    return str(int(value)) if float(value).is_integer() else f"{value:.2f}"


def listing_code(item: Property) -> str:
    return f"crm-{item.id}"


def default_title(item: Property) -> str:
    parts = [f"{TYPE_NAMES.get(item.property_type, item.property_type.capitalize())} "
             f"{OPERATION_NAMES.get(item.operation_type, '')}".strip()]
    if item.rooms:
        parts.append("Monoambiente" if item.rooms == 1 else f"{item.rooms} ambientes")
    elif item.bedrooms:
        parts.append("1 dormitorio" if item.bedrooms == 1 else f"{item.bedrooms} dormitorios")
    parts.append(item.city)
    return " · ".join(parts)[:MAX_TITLE]


def public_media_url(storage: Storage, key: str) -> str:
    url = storage.url(key)
    if url.startswith(("http://", "https://")):
        return url
    base = settings.public_media_base_url or settings.frontend_url
    return base.rstrip("/") + "/" + url.lstrip("/")


def _is_private_url(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    if host == "localhost" or host.endswith((".local", ".localhost")):
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return address.is_private or address.is_loopback


# ---------------------------------------------------------------------------------------------
# Cuenta
# ---------------------------------------------------------------------------------------------


def get_account(db: Session) -> PortalAccount | None:
    return db.scalars(select(PortalAccount).where(PortalAccount.portal == PORTAL)).first()


def verify_association(db: Session, api: ZonapropApi, account: PortalAccount) -> bool:
    """Consulta a Zonaprop si la inmobiliaria ya autorizó al CRM. Hace commit."""
    try:
        codes = {str(row.get("codigoInmobiliaria")) for row in api.agencies() if isinstance(row, dict)}
    except PortalError as exc:
        account.last_error = str(exc)
        db.commit()
        raise
    associated = account.agency_code in codes
    if associated and not account.associated:
        account.associated_at = _now()
    account.associated = associated
    account.last_error = None if associated else "La inmobiliaria todavía no autorizó al CRM en Zonaprop."
    db.commit()
    return associated


# ---------------------------------------------------------------------------------------------
# Avisos
# ---------------------------------------------------------------------------------------------


def get_publication(db: Session, property_id: int) -> PortalPublication | None:
    return db.scalars(
        select(PortalPublication).where(
            PortalPublication.property_id == property_id, PortalPublication.portal == PORTAL
        )
    ).first()


def mark_outdated(db: Session, property_id: int) -> None:
    """La propiedad cambió: sus avisos publicados (o en proceso) quedan con cambios sin enviar."""
    db.execute(
        update(PortalPublication)
        .where(PortalPublication.property_id == property_id, PortalPublication.status.in_(LIVE_STATUSES))
        .values(outdated=True)
    )


def live_publications(db: Session) -> int:
    """Avisos que siguen en Zonaprop (no se pueden perder de vista)."""
    return len(db.scalars(
        select(PortalPublication.id).where(
            PortalPublication.portal == PORTAL, PortalPublication.status.in_(LIVE_STATUSES)
        )
    ).all())


def listing_problems(item: Property, account: PortalAccount | None) -> list[str]:
    """Lo que falta para poder publicar (bloquea la publicación)."""
    problems: list[str] = []
    if not settings.zonaprop_enabled:
        problems.append("La integración con Zonaprop todavía no está configurada en el servidor.")
    if account is None:
        problems.append("Falta cargar los datos de la cuenta de Zonaprop (lo hace un administrador).")
    elif not account.associated:
        problems.append("La inmobiliaria todavía no autorizó al CRM en Zonaprop (lo hace un administrador).")
    if item.status not in PUBLISHABLE_STATUSES:
        problems.append(f"La propiedad está {item.status}: solo se publican las disponibles o reservadas.")
    if not item.price:
        problems.append("Falta el precio.")
    if len((item.description or "").strip()) < MIN_DESCRIPTION:
        problems.append(f"La descripción tiene que tener al menos {MIN_DESCRIPTION} caracteres.")
    if not item.images:
        problems.append("Falta al menos una foto.")
    return problems


def listing_warnings(item: Property, storage: Storage) -> list[str]:
    """Avisos que no bloquean la publicación."""
    warnings: list[str] = []
    if item.images and _is_private_url(public_media_url(storage, item.images[0].original_key)):
        warnings.append(
            "Las fotos están en este equipo: Zonaprop no puede descargarlas hasta que el CRM esté publicado en internet."
        )
    if item.area_m2 is None:
        warnings.append("Sin superficie total el aviso pierde visibilidad en Zonaprop.")
    if item.property_type not in ("terreno",) and item.rooms is None:
        warnings.append("Conviene cargar los ambientes: es el primer filtro de búsqueda en Zonaprop.")
    return warnings


def suggest_property_type(api: ZonapropApi, item: Property) -> str | None:
    """Id del tipo de Zonaprop cuyo nombre coincide con el tipo de la propiedad."""
    wanted = _plain(TYPE_NAMES.get(item.property_type, item.property_type))
    try:
        types = api.property_types()
    except PortalError:
        return None
    for row in types:
        name = _plain(str(row.get("categoria") or row.get("nombre") or ""))
        if name == wanted or name.startswith(wanted + "_"):
            return str(row.get("id"))
    return None


def _operation(api: ZonapropApi, operation_type: str) -> str:
    wanted = OPERATIONS[operation_type]
    try:
        available = api.operations()
    except PortalError:
        return wanted
    if wanted in available or not available:
        return wanted
    if operation_type == "alquiler_temporal":
        return next((op for op in available if "TEMPORA" in op.upper()), wanted)
    return wanted


def _characteristics(api: ZonapropApi, item: Property, property_type_id: str) -> list[dict[str, str]]:
    try:
        catalog = api.characteristics(property_type_id)
    except PortalError:
        catalog = []
    ids = {str(row.get("id")) for row in catalog if isinstance(row, dict)}

    def find(keywords: tuple[str, ...]) -> str | None:
        for row in catalog:
            names = [str(row.get("id") or "")] + [str(alias) for alias in row.get("alias") or []]
            if any(word in _plain(name) for name in names for word in keywords):
                return str(row.get("id"))
        return None

    out: list[dict[str, str]] = []
    for field, default_id, keywords in FEATURES:
        value = getattr(item, field)
        if value is None:
            continue
        # Sin catálogo (o si el tipo usa el id habitual) va el id habitual.
        feature_id = default_id if not ids or default_id in ids else find(keywords)
        if feature_id:
            out.append({"id": feature_id, "valor": _number(value)})
    if "CON1" in ids and (item.area_m2 is not None or item.covered_area_m2 is not None):
        out.append({"id": "CON1", "idValor": "M2"})
    return out


def build_listing(
    api: ZonapropApi, item: Property, publication: PortalPublication, account: PortalAccount, storage: Storage
) -> dict[str, Any]:
    code = listing_code(item)
    location: dict[str, Any] = {"idUbicacion": publication.location_id, "direccion": item.address}
    if item.latitude is not None and item.longitude is not None:
        location.update(latitud=str(item.latitude), longitud=str(item.longitude), muestraMapa="APROXIMADO")
    return {
        "codigoAviso": code,
        "claveReferencia": code,
        "titulo": publication.title or default_title(item),
        "descripcion": (item.description or "").strip(),
        "publicador": {
            "codigoInmobiliaria": account.agency_code,
            "nombreDeContacto": account.contact_name,
            "emailDeContacto": account.contact_email,
            "telefonoDeContacto": account.contact_phone,
        },
        "publicacion": {"tipoDePublicacion": publication.plan},
        "tipoDePropiedad": {"idTipo": publication.property_type_id},
        "localizacion": location,
        "precios": [{"operacion": _operation(api, item.operation_type), "monto": _number(item.price or 0),
                     "moneda": item.currency}],
        "caracteristicas": _characteristics(api, item, publication.property_type_id),
        "multimedia": {
            # El original: Zonaprop arma sus propios tamaños a partir de la foto en alta calidad.
            "imagenes": [
                {"titulo": f"Foto {position}", "urlImagenOriginal": public_media_url(storage, image.original_key)}
                for position, image in enumerate(item.images, start=1)
            ],
        },
    }


def _apply_result(publication: PortalPublication, result: dict[str, Any], *, was_live: bool) -> None:
    messages = portal_messages(result)
    errors = [m["text"] for m in messages if m["type"] == "error"]
    publication.messages = messages
    publication.portal_listing_id = str(result.get("idAviso") or publication.portal_listing_id or "") or None
    if errors or result.get("error"):
        # Si el aviso ya estaba en Zonaprop, el rechazo es solo de la actualización: el anterior
        # sigue publicado y conserva su estado (y los botones para consultarlo o bajarlo).
        if not was_live:
            publication.status = "error"
        publication.last_error = errors[0] if errors else "Zonaprop rechazó el aviso."
        return
    publication.status = STATUS_MAP.get(str(result.get("estado") or "").upper(), "procesando")
    publication.last_error = None


def publish(
    db: Session, api: ZonapropApi, storage: Storage, item: Property, publication: PortalPublication,
    account: PortalAccount,
) -> None:
    """Crea o actualiza el aviso. Ante un error del portal guarda el detalle y relanza PortalError."""
    was_live = publication.status in LIVE_STATUSES
    if not was_live:
        # Publicar consume un aviso del plan: si se sabe que no quedan, ni se intenta.
        try:
            available = api.availability(account.agency_code)
        except PortalError:
            available = {}
        if publication.plan in available and available[publication.plan] <= 0:
            raise NoCreditsError(f"No quedan avisos disponibles del plan {publication.plan} en Zonaprop.")

    was_online = publication.status == "online"
    try:
        result = api.upsert_listing(account.agency_code, publication.listing_code, build_listing(
            api, item, publication, account, storage
        ))
    except PortalError as exc:
        publication.messages = exc.messages
        publication.last_error = str(exc)
        if not was_live:
            publication.status = "error"
        raise
    _apply_result(publication, result, was_live=was_live)
    publication.synced_at = _now()
    if publication.last_error is None:
        publication.outdated = False
    if publication.status == "online" and not was_online:
        publication.published_at = _now()
        publication.unpublished_at = None


def unpublish(api: ZonapropApi, publication: PortalPublication, account: PortalAccount) -> None:
    try:
        result = api.unpublish_listing(account.agency_code, publication.listing_code)
    except PortalError as exc:
        if not exc.not_found:
            publication.last_error = str(exc)
            raise
        result = {}
    messages = portal_messages(result)
    errors = [m["text"] for m in messages if m["type"] == "error"]
    publication.messages = messages
    if errors and str(result.get("estado") or "").upper() != "OFFLINE":
        # Respuesta 200 con el rechazo adentro: el aviso sigue en Zonaprop.
        publication.last_error = errors[0]
        raise PortalError(f"Zonaprop no despublicó el aviso: {errors[0]}", messages=messages)
    publication.status = "offline"
    publication.last_error = None
    publication.outdated = False
    publication.unpublished_at = _now()


def refresh_status(api: ZonapropApi, publication: PortalPublication, account: PortalAccount) -> None:
    body = api.listing_status(account.agency_code, publication.listing_code) or {}
    messages = portal_messages(body)
    for image in body.get("statusImagenes") or []:
        if isinstance(image, dict) and image.get("error"):
            messages.append({"type": "warning", "code": "IMAGEN", "text": f"Una foto no se pudo descargar: {image['error']}"})
    publication.messages = messages
    estado = str(body.get("estado") or "").upper()
    if estado in STATUS_MAP:
        publication.status = STATUS_MAP[estado]
    if body.get("idAvisoNavplat"):
        publication.portal_listing_id = str(body["idAvisoNavplat"])
    publication.checked_at = _now()


# ---------------------------------------------------------------------------------------------
# Consultas
# ---------------------------------------------------------------------------------------------


def _parse_date(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value / 1000, tz=timezone.utc)
    text = str(value).strip()
    for pattern in ("%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S",
                    "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            parsed = datetime.strptime(text, pattern)
        except ValueError:
            continue
        # Sin zona: hora de Argentina (UTC-3).
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone(timedelta(hours=-3)))
    return None


def lead_from_message(row: dict[str, Any]) -> IncomingLead | None:
    """Una consulta de la API (GET mensajes)."""
    external_id = row.get("idMensaje") or row.get("id")
    if external_id is None:
        return None
    return IncomingLead(
        portal=PORTAL,
        external_id=str(external_id),
        name=str(row.get("nombre") or ""),
        email=row.get("email"),
        phone=row.get("telefono"),
        message=row.get("textoMensaje"),
        listing_code=row.get("codigoAviso"),
        contact_type=row.get("idContactoAccion"),
        received_at=_parse_date(row.get("fecha")),
        payload=row,
    )


def lead_from_callback(body: dict[str, Any]) -> IncomingLead | None:
    """Una consulta avisada por callback (evento CONTACTO_MENSAJE, cuerpo en español)."""
    external_id = body.get("idMensaje") or body.get("idEvento")
    if external_id is None:
        return None
    contact_type = body.get("idTipoContacto")
    return IncomingLead(
        portal=PORTAL,
        external_id=str(external_id),
        name=str(body.get("nombre") or ""),
        email=body.get("email"),
        phone=body.get("telefono"),
        message=body.get("mensaje"),
        listing_code=body.get("referencia") or body.get("codigoAviso"),
        contact_type=int(contact_type) if str(contact_type or "").isdigit() else None,
        received_at=_parse_date(body.get("fechaRegistro")),
        payload=body,
    )


def sync_leads(db: Session, api: ZonapropApi, *, force: bool = False) -> int:
    """Trae las consultas nuevas. Sin configuración o si Zonaprop falla devuelve 0 (la pantalla
    que lo llama no se rompe); el error queda en la cuenta."""
    account = get_account(db)
    if not settings.zonaprop_enabled or account is None or not account.associated:
        return 0
    now = _now()
    checked = _aware(account.leads_checked_at)
    pending = account.leads_next_page > 0
    # Una tanda a medias sigue en la próxima llamada, sin esperar.
    if not force and not pending and checked is not None and now - checked < LEADS_THROTTLE:
        return 0
    # El cursor (leads_synced_at) solo avanza cuando una tanda termina: si falla o queda a medias,
    # la próxima vuelve a pedir desde la misma fecha. Un día de solapamiento cubre las que llegan
    # mientras tanto; las repetidas se descartan.
    cursor = _aware(account.leads_synced_at)
    since = ((cursor or now - LEADS_FIRST_SYNC) - timedelta(days=1)).date()
    agency_code = account.agency_code
    first_page = account.leads_next_page
    account.leads_checked_at = now
    db.commit()

    imported = 0
    page = first_page
    finished = False
    try:
        while page < first_page + LEADS_MAX_PAGES:
            body = api.messages(agency_code, since, page) or {}
            rows = body.get("content") or []
            for row in rows:
                lead = lead_from_message(row) if isinstance(row, dict) else None
                if lead is not None and import_lead(db, lead) is not None:
                    imported += 1
            page += 1
            if len(rows) < int(body.get("size") or LEADS_PAGE_SIZE):
                finished = True
                break
    except PortalError as exc:
        db.rollback()
        account = get_account(db)
        if account is not None:
            account.last_error = str(exc)
            db.commit()
        logger.warning("No se pudieron leer las consultas de Zonaprop: %s", exc)
        return imported

    account = get_account(db)
    if account is not None:
        if finished:
            account.leads_synced_at = now
            account.leads_next_page = 0
        else:
            account.leads_next_page = page  # quedaron páginas: se sigue desde acá
        db.commit()
    return imported


def _aware(value: datetime | None) -> datetime | None:
    return value.replace(tzinfo=timezone.utc) if value is not None and value.tzinfo is None else value
