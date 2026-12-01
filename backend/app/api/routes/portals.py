"""Portales inmobiliarios: cuenta de Zonaprop (admin), catálogos, publicación de propiedades y
consultas recibidas. Los callbacks que manda Zonaprop están en `portal_hooks.py` (sin sesión)."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import db_session, get_current_user, require_admin
from app.core.config import settings
from app.models.client import Client
from app.models.portal import PortalAccount, PortalLead, PortalPublication
from app.models.property import Property
from app.models.user import User
from app.schemas.portal import (
    CallbackSetupRequest,
    LeadRef,
    LeadSyncResult,
    PortalAccountRead,
    PortalAccountUpdate,
    PortalLeadRead,
    PortalLocation,
    PortalOption,
    PortalOptions,
    PortalPlan,
    PropertyPortalStatus,
    PublicationDraft,
    PublicationRead,
    PublishRequest,
)
from app.services.client_access import visible_clients
from app.services.crm import client_name, log_activity
from app.services.permissions import can_edit_property, forbidden
from app.services.portals import zonaprop as zp
from app.services.portals.leads import PORTAL_NAMES, contact_type_label
from app.services.portals.zonaprop_api import PortalError, ZonapropApi, get_zonaprop_api, login_script_url
from app.services.storage import Storage, get_storage

router = APIRouter()
property_router = APIRouter()

NOT_CONFIGURED = "La integración con Zonaprop todavía no está configurada en el servidor."
CALLBACK_EVENTS = ["CONTACTO_MENSAJE"]


def _require_enabled() -> None:
    if not settings.zonaprop_enabled:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=NOT_CONFIGURED)


def _bad_gateway(exc: PortalError) -> HTTPException:
    return HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))


def _account_read(account: PortalAccount | None) -> PortalAccountRead:
    base = {
        "portal": zp.PORTAL,
        "name": PORTAL_NAMES[zp.PORTAL],
        "enabled": settings.zonaprop_enabled,
        "environment": settings.zonaprop_environment,
        "callbacks_ready": bool(settings.zonaprop_callback_secret),
    }
    if account is None:
        return PortalAccountRead(**base, configured=False)
    return PortalAccountRead(
        **base,
        configured=True,
        agency_code=account.agency_code,
        contact_name=account.contact_name,
        contact_email=account.contact_email,
        contact_phone=account.contact_phone,
        default_plan=account.default_plan,
        associated=account.associated,
        associated_at=account.associated_at,
        leads_synced_at=account.leads_synced_at,
        last_error=account.last_error,
        login_script_url=login_script_url(account.agency_code),
    )


def _ready_account(db: Session) -> PortalAccount:
    account = zp.get_account(db)
    if account is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Falta cargar los datos de la cuenta de Zonaprop (lo hace un administrador).",
        )
    return account


# ---------------------------------------------------------------------------------------------
# Cuenta de la inmobiliaria
# ---------------------------------------------------------------------------------------------


@router.get("/zonaprop", response_model=PortalAccountRead)
def get_account(db: Session = Depends(db_session)) -> PortalAccountRead:
    return _account_read(zp.get_account(db))


@router.put("/zonaprop", response_model=PortalAccountRead)
def update_account(
    payload: PortalAccountUpdate,
    db: Session = Depends(db_session),
    _admin: User = Depends(require_admin),
) -> PortalAccountRead:
    account = zp.get_account(db)
    if account is None:
        account = PortalAccount(portal=zp.PORTAL, **payload.model_dump())
        db.add(account)
    else:
        if account.agency_code != payload.agency_code:
            # Otro código es otra inmobiliaria para Zonaprop. Sus avisos quedarían fuera de alcance
            # (despublicar o consultar apuntaría a la inmobiliaria nueva), así que primero se bajan.
            live = zp.live_publications(db)
            if live:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(f"Hay {live} {'aviso publicado' if live == 1 else 'avisos publicados'} en Zonaprop con "
                            "este código. Despublicalos antes de cambiar el código de la inmobiliaria."),
                )
            # Hay que volver a asociarla.
            account.associated = False
            account.associated_at = None
            account.leads_synced_at = None
            account.leads_checked_at = None
            account.leads_next_page = 0
        for field, value in payload.model_dump().items():
            setattr(account, field, value)
    db.commit()
    db.refresh(account)
    return _account_read(account)


@router.post("/zonaprop/verify", response_model=PortalAccountRead)
def verify_account(
    db: Session = Depends(db_session),
    api: ZonapropApi = Depends(get_zonaprop_api),
    _admin: User = Depends(require_admin),
) -> PortalAccountRead:
    """Pregunta a Zonaprop si la inmobiliaria ya autorizó al CRM (después del botón "Login")."""
    _require_enabled()
    account = _ready_account(db)
    try:
        zp.verify_association(db, api, account)
    except PortalError as exc:
        raise _bad_gateway(exc) from exc
    db.refresh(account)
    return _account_read(account)


@router.post("/zonaprop/callbacks", response_model=PortalAccountRead)
def setup_callbacks(
    payload: CallbackSetupRequest,
    db: Session = Depends(db_session),
    api: ZonapropApi = Depends(get_zonaprop_api),
    _admin: User = Depends(require_admin),
) -> PortalAccountRead:
    """Le indica a Zonaprop a qué URL avisar las consultas nuevas. Requiere el CRM publicado con
    HTTPS y ZONAPROP_CALLBACK_SECRET configurado."""
    _require_enabled()
    if not settings.zonaprop_callback_secret:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Falta ZONAPROP_CALLBACK_SECRET en el servidor para validar los callbacks.",
        )
    try:
        api.configure_callbacks(payload.url, settings.zonaprop_callback_secret, CALLBACK_EVENTS)
    except PortalError as exc:
        raise _bad_gateway(exc) from exc
    return _account_read(zp.get_account(db))


# ---------------------------------------------------------------------------------------------
# Catálogos
# ---------------------------------------------------------------------------------------------


@router.get("/zonaprop/options", response_model=PortalOptions)
def get_options(db: Session = Depends(db_session), api: ZonapropApi = Depends(get_zonaprop_api)) -> PortalOptions:
    """Planes (con los avisos disponibles de cada uno) y tipos de propiedad de Zonaprop."""
    _require_enabled()
    try:
        plans = api.plans()
        types = api.property_types()
    except PortalError as exc:
        raise _bad_gateway(exc) from exc
    available: dict[str, int] = {}
    account = zp.get_account(db)
    if account is not None and account.associated:
        try:
            available = api.availability(account.agency_code)
        except PortalError:
            available = {}
    names = list(dict.fromkeys([*plans, *available]))
    return PortalOptions(
        plans=[PortalPlan(name=name, available=available.get(name)) for name in names],
        property_types=[
            PortalOption(id=str(row["id"]), name=str(row.get("categoria") or row.get("nombre") or row["id"]))
            for row in types
            if isinstance(row, dict) and row.get("id")
        ],
    )


def _locations(rows: list[dict]) -> list[PortalLocation]:
    return [
        PortalLocation(id=str(row["id"]), name=str(row.get("nombre") or row["id"]), full_name=row.get("nombreCompleto"))
        for row in rows
    ]


@router.get("/zonaprop/locations", response_model=list[PortalLocation])
def get_locations(
    parent_id: str | None = Query(default=None, max_length=40, pattern=r"^[A-Za-z0-9_-]+$"),
    api: ZonapropApi = Depends(get_zonaprop_api),
) -> list[PortalLocation]:
    """Ubicaciones de Zonaprop por nivel: sin `parent_id` las provincias; con él, sus hijas."""
    _require_enabled()
    try:
        return _locations(api.locations(parent_id))
    except PortalError as exc:
        raise _bad_gateway(exc) from exc


@router.get("/zonaprop/locations/at", response_model=list[PortalLocation])
def get_locations_at(
    lat: float = Query(ge=-90, le=90),
    lng: float = Query(ge=-180, le=180),
    api: ZonapropApi = Depends(get_zonaprop_api),
) -> list[PortalLocation]:
    """Ubicaciones de Zonaprop que corresponden a unas coordenadas."""
    _require_enabled()
    try:
        return _locations(api.locations_at(lat, lng))
    except PortalError as exc:
        raise _bad_gateway(exc) from exc


# ---------------------------------------------------------------------------------------------
# Consultas
# ---------------------------------------------------------------------------------------------


@router.post("/zonaprop/leads/sync", response_model=LeadSyncResult)
def sync_leads(
    force: bool = Query(default=False, description="Ignora la espera mínima entre consultas"),
    db: Session = Depends(db_session),
    api: ZonapropApi = Depends(get_zonaprop_api),
) -> LeadSyncResult:
    """Trae las consultas nuevas de Zonaprop. El inicio y la lista de clientes lo llaman solos:
    sin configuración, sin asociar o si Zonaprop falla devuelve 0."""
    return LeadSyncResult(imported=zp.sync_leads(db, api, force=force))


@router.get("/leads", response_model=list[PortalLeadRead])
def list_leads(
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(db_session),
    current_user: User = Depends(get_current_user),
) -> list[PortalLeadRead]:
    """Últimas consultas de portales de los clientes que el usuario puede ver."""
    query = select(PortalLead).join(Client, PortalLead.client_id == Client.id)
    condition = visible_clients(current_user)
    if condition is not None:
        query = query.where(condition)
    rows = db.scalars(query.order_by(PortalLead.received_at.desc(), PortalLead.id.desc()).limit(limit)).unique().all()
    return [
        PortalLeadRead(
            id=row.id,
            portal=row.portal,
            contact_type=contact_type_label(row.contact_type),
            name=row.name,
            email=row.email,
            phone=row.phone,
            message=row.message,
            received_at=row.received_at,
            property=LeadRef(id=row.property.id, name=row.property.address) if row.property else None,
            client=LeadRef(id=row.client.id, name=client_name(row.client)) if row.client else None,
        )
        for row in rows
    ]


# ---------------------------------------------------------------------------------------------
# Publicación de una propiedad
# ---------------------------------------------------------------------------------------------


def _property_or_404(db: Session, property_id: int) -> Property:
    item = db.get(Property, property_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Propiedad no encontrada")
    return item


def _editable(db: Session, property_id: int, user: User) -> Property:
    item = _property_or_404(db, property_id)
    if not can_edit_property(item, user):
        raise forbidden("Solo quien cargó la propiedad o un administrador puede publicarla")
    return item


def _portal_status(
    db: Session, api: ZonapropApi, storage: Storage, item: Property, user: User
) -> PropertyPortalStatus:
    account = zp.get_account(db)
    publication = zp.get_publication(db, item.id)
    property_type_id = publication.property_type_id if publication else None
    if property_type_id is None and settings.zonaprop_enabled and account is not None and account.associated:
        property_type_id = zp.suggest_property_type(api, item)
    return PropertyPortalStatus(
        portal=zp.PORTAL,
        name=PORTAL_NAMES[zp.PORTAL],
        enabled=settings.zonaprop_enabled,
        can_manage=can_edit_property(item, user),
        publication=PublicationRead.model_validate(publication) if publication else None,
        draft=PublicationDraft(
            title=(publication.title if publication and publication.title else zp.default_title(item)),
            plan=publication.plan if publication else (account.default_plan if account else None),
            property_type_id=property_type_id,
            location_id=publication.location_id if publication else None,
            location_name=publication.location_name if publication else None,
        ),
        problems=zp.listing_problems(item, account),
        warnings=zp.listing_warnings(item, storage),
    )


@property_router.get("/{property_id}/portals", response_model=list[PropertyPortalStatus])
def get_property_portals(
    property_id: int,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    api: ZonapropApi = Depends(get_zonaprop_api),
    current_user: User = Depends(get_current_user),
) -> list[PropertyPortalStatus]:
    """Estado de la propiedad en cada portal y lo que falta para publicarla."""
    return [_portal_status(db, api, storage, _property_or_404(db, property_id), current_user)]


@property_router.put("/{property_id}/portals/zonaprop", response_model=PropertyPortalStatus)
def publish_property(
    property_id: int,
    payload: PublishRequest,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    api: ZonapropApi = Depends(get_zonaprop_api),
    current_user: User = Depends(get_current_user),
) -> PropertyPortalStatus:
    """Publica la propiedad en Zonaprop o actualiza el aviso con los datos y fotos actuales."""
    item = _editable(db, property_id, current_user)
    account = zp.get_account(db)
    if problems := zp.listing_problems(item, account):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=" ".join(problems))
    assert account is not None

    publication = zp.get_publication(db, item.id)
    changes = payload.model_dump(exclude_unset=True)
    if publication is None:
        plan = payload.plan or account.default_plan
        property_type_id = payload.property_type_id or zp.suggest_property_type(api, item)
        missing = [
            message
            for value, message in (
                (plan, "Elegí el plan de publicación."),
                (property_type_id, "Elegí el tipo de propiedad de Zonaprop."),
                (payload.location_id, "Elegí la ubicación de Zonaprop."),
            )
            if not value
        ]
        if missing:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=" ".join(missing))
        publication = PortalPublication(
            property_id=item.id,
            portal=zp.PORTAL,
            listing_code=zp.listing_code(item),
            status="offline",  # todavía no está en Zonaprop: publish() le pone el estado real
            plan=plan,
            title=payload.title or None,
            property_type_id=property_type_id,
            location_id=payload.location_id,
            location_name=payload.location_name,
            messages=[],
            created_by_id=current_user.id,
        )
        db.add(publication)
        db.flush()
    else:
        for field in ("plan", "property_type_id", "location_id", "location_name"):
            if changes.get(field):
                setattr(publication, field, changes[field])
        if "title" in changes:
            publication.title = changes["title"] or None

    action = "actualizó" if publication.status == "online" else "publicó"
    try:
        zp.publish(db, api, storage, item, publication, account)
    except zp.NoCreditsError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except PortalError as exc:
        db.commit()  # queda el error en el aviso para mostrarlo
        raise _bad_gateway(exc) from exc

    if publication.last_error is None:  # Zonaprop lo aceptó
        log_activity(
            db,
            kind="publicacion_portal",
            description=f"Se {action} en Zonaprop la propiedad {item.address} (plan {publication.plan}).",
            user=current_user,
            property=item,
        )
    db.commit()
    db.refresh(item)
    return _portal_status(db, api, storage, item, current_user)


@property_router.delete("/{property_id}/portals/zonaprop", response_model=PropertyPortalStatus)
def unpublish_property(
    property_id: int,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    api: ZonapropApi = Depends(get_zonaprop_api),
    current_user: User = Depends(get_current_user),
) -> PropertyPortalStatus:
    """Da de baja el aviso en Zonaprop (queda offline; se puede volver a publicar)."""
    item = _editable(db, property_id, current_user)
    _require_enabled()
    account = _ready_account(db)
    publication = zp.get_publication(db, item.id)
    if publication is None or publication.status == "offline":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="La propiedad no está publicada en Zonaprop")
    try:
        zp.unpublish(api, publication, account)
    except PortalError as exc:
        db.commit()
        raise _bad_gateway(exc) from exc
    log_activity(
        db,
        kind="publicacion_portal",
        description=f"Se despublicó de Zonaprop la propiedad {item.address}.",
        user=current_user,
        property=item,
    )
    db.commit()
    return _portal_status(db, api, storage, item, current_user)


@property_router.post("/{property_id}/portals/zonaprop/refresh", response_model=PropertyPortalStatus)
def refresh_property_portal(
    property_id: int,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    api: ZonapropApi = Depends(get_zonaprop_api),
    current_user: User = Depends(get_current_user),
) -> PropertyPortalStatus:
    """Consulta a Zonaprop el estado del aviso (online, errores, fotos que no pudo descargar)."""
    item = _property_or_404(db, property_id)
    _require_enabled()
    account = _ready_account(db)
    publication = zp.get_publication(db, item.id)
    if publication is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="La propiedad no tiene aviso en Zonaprop")
    try:
        zp.refresh_status(api, publication, account)
    except PortalError as exc:
        raise _bad_gateway(exc) from exc
    db.commit()
    return _portal_status(db, api, storage, item, current_user)
