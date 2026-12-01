import logging
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import db_session, get_current_user, require_admin
from app.core.config import settings
from app.models.property import Property, PropertyImage
from app.models.user import User
from app.schemas.property import (
    PropertyOwnerClient,
    REQUIRED_PROPERTY_FIELDS,
    ImageOrderRequest,
    ImageUrls,
    OperationType,
    PropertyCreate,
    PropertyFields,
    PropertyImageRead,
    PropertyListResponse,
    PropertyRead,
    PropertyStatus,
    PropertySummary,
    PropertyType,
    PropertyUpdate,
    coordinates_error,
    status_error,
)
from app.services.client_access import can_see
from app.services.permissions import can_edit_property, forbidden
from app.services.crm import client_name, log_activity, money_text
from app.services.images import ImageProcessingError, process_image
from app.models.crm import Visit
from app.services.google_calendar import GoogleApi, get_google_api, remove_events_where
from app.services.portals import zonaprop as zp
from app.services.portals.zonaprop_api import PortalError, ZonapropApi, get_zonaprop_api
from app.services.storage import Storage, get_storage

logger = logging.getLogger(__name__)

router = APIRouter()

READ_CHUNK = 1024 * 1024


# ---------------------------------------------------------------------------
# Serialización
# ---------------------------------------------------------------------------


def _image_read(image: PropertyImage, storage: Storage) -> PropertyImageRead:
    return PropertyImageRead(
        id=image.id,
        position=image.position,
        width=image.width,
        height=image.height,
        size_bytes=image.size_bytes,
        content_type=image.content_type,
        urls=ImageUrls(
            original=storage.url(image.original_key),
            large=storage.url(image.large_key),
            thumb=storage.url(image.thumb_key),
        ),
    )


def _summary_fields(item: Property, storage: Storage) -> dict:
    fields = PropertyFields.model_validate(item).model_dump()
    return {
        **fields,
        "id": item.id,
        "created_by": item.created_by,
        "cover": _image_read(item.images[0], storage) if item.images else None,
        "image_count": len(item.images),
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def _property_read(item: Property, storage: Storage, viewer: User) -> PropertyRead:
    owner = item.owner_client
    return PropertyRead(
        **_summary_fields(item, storage),
        can_edit=can_edit_property(item, viewer),
        images=[_image_read(image, storage) for image in item.images],
        owner_client=(
            PropertyOwnerClient(id=owner.id, name=client_name(owner), phone=owner.phone)
            if owner is not None and can_see(owner, viewer)
            else None
        ),
    )


def _editable_property_or_404(db: Session, property_id: int, user: User, *, lock: bool = False) -> Property:
    item = _get_property_or_404(db, property_id, lock=lock)
    if not can_edit_property(item, user):
        raise forbidden("Solo quien cargó la propiedad o un administrador puede modificarla")
    return item


def _price_text(price: float | None, currency: str) -> str:
    return money_text(price, currency) if price else "sin precio"


def _property_changes(item: Property, changes: dict) -> list[str]:
    """Cambios que quedan en el historial (los que importan para el negocio)."""
    out: list[str] = []
    for field, label in (("address", "dirección"), ("operation_type", "operación"), ("status", "estado")):
        if field in changes and changes[field] != getattr(item, field):
            out.append(f"{label} {getattr(item, field)} → {changes[field]}".replace("_", " "))
    new_price = changes.get("price", item.price)
    new_currency = changes.get("currency", item.currency)
    if (new_price, new_currency) != (item.price, item.currency):
        out.append(f"precio {_price_text(item.price, item.currency)} → {_price_text(new_price, new_currency)}")
    return out


def _get_property_or_404(db: Session, property_id: int, *, lock: bool = False) -> Property:
    """Con `lock=True` bloquea la fila (Postgres) hasta el commit: serializa los cambios de la
    galería de una misma propiedad (límite de fotos, posiciones y portada)."""
    # Solo la fila de la propiedad: Postgres no permite bloquear el lado opcional de los JOIN
    # con que se cargan quien la cargó y el propietario.
    item = db.get(Property, property_id, with_for_update={"of": Property} if lock else None)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Propiedad no encontrada")
    return item


def _delete_files(storage: Storage, keys: list[str]) -> None:
    """Borra archivos del storage sin cortar la request si alguno falla."""
    for key in keys:
        try:
            storage.delete(key)
        except Exception:  # noqa: BLE001 - un archivo huérfano no debe romper la operación
            logger.exception("No se pudo borrar %s del storage", key)


# ---------------------------------------------------------------------------
# Propiedades
# ---------------------------------------------------------------------------


@router.get("", response_model=PropertyListResponse)
def list_properties(
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    q: str | None = Query(default=None, max_length=100, description="Buscar por dirección, ciudad o descripción"),
    status_value: PropertyStatus | None = Query(default=None, alias="status"),
    operation_type: OperationType | None = Query(default=None),
    property_type: PropertyType | None = Query(default=None),
    bedrooms_min: int | None = Query(default=None, ge=0, le=100, description="Dormitorios, como mínimo"),
    bathrooms_min: int | None = Query(default=None, ge=0, le=100, description="Baños, como mínimo"),
    area_min: float | None = Query(default=None, ge=0, description="Superficie mínima en m²"),
    area_max: float | None = Query(default=None, ge=0, description="Superficie máxima en m²"),
    created_by: int | None = Query(default=None, description="Id del usuario que la cargó"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
) -> PropertyListResponse:
    query = select(Property)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.where(
            or_(Property.address.ilike(term), Property.city.ilike(term), Property.description.ilike(term))
        )
    if status_value:
        query = query.where(Property.status == status_value)
    if operation_type:
        query = query.where(Property.operation_type == operation_type)
    if property_type:
        query = query.where(Property.property_type == property_type)
    # Las propiedades sin el dato cargado quedan afuera cuando se filtra por ese dato.
    if bedrooms_min is not None:
        query = query.where(Property.bedrooms >= bedrooms_min)
    if bathrooms_min is not None:
        query = query.where(Property.bathrooms >= bathrooms_min)
    if area_min is not None:
        query = query.where(Property.area_m2 >= area_min)
    if area_max is not None:
        query = query.where(Property.area_m2 <= area_max)
    if created_by is not None:
        query = query.where(Property.created_by_id == created_by)

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        query.order_by(Property.created_at.desc(), Property.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return PropertyListResponse(
        items=[
            PropertySummary(**_summary_fields(item, storage), can_edit=can_edit_property(item, current_user))
            for item in items
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=PropertyRead, status_code=status.HTTP_201_CREATED)
def create_property(
    payload: PropertyCreate,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    current_user: User = Depends(get_current_user),
) -> PropertyRead:
    item = Property(**payload.model_dump(), created_by_id=current_user.id)
    db.add(item)
    db.flush()
    log_activity(
        db,
        kind="propiedad_creada",
        description=f"Se cargó la propiedad {item.address} ({item.city}), en {item.operation_type}.",
        user=current_user,
        property=item,
    )
    db.commit()
    db.refresh(item)
    return _property_read(item, storage, current_user)


@router.get("/{property_id}", response_model=PropertyRead)
def get_property(
    property_id: int,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    current_user: User = Depends(get_current_user),
) -> PropertyRead:
    return _property_read(_get_property_or_404(db, property_id), storage, current_user)


@router.patch("/{property_id}", response_model=PropertyRead)
def update_property(
    property_id: int,
    payload: PropertyUpdate,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    current_user: User = Depends(get_current_user),
) -> PropertyRead:
    item = _editable_property_or_404(db, property_id, current_user)
    changes = payload.model_dump(exclude_unset=True)

    null_required = sorted(field for field in REQUIRED_PROPERTY_FIELDS if field in changes and changes[field] is None)
    if null_required:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=[
                {"loc": ["body", field], "msg": "Este campo es obligatorio", "type": "missing"}
                for field in null_required
            ],
        )

    operation_type = changes.get("operation_type", item.operation_type)
    new_status = changes.get("status", item.status)
    if message := status_error(operation_type, new_status):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=[{"loc": ["body", "status"], "msg": message, "type": "value_error"}],
        )

    latitude = changes.get("latitude", item.latitude)
    longitude = changes.get("longitude", item.longitude)
    if message := coordinates_error(latitude, longitude):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=[{"loc": ["body", "latitude"], "msg": message, "type": "value_error"}],
        )

    summary = _property_changes(item, changes)
    for field, value in changes.items():
        setattr(item, field, value)
    if changes:
        zp.mark_outdated(db, item.id)
    if summary:
        log_activity(
            db,
            kind="propiedad_actualizada",
            description=f"Propiedad {item.address}: {'; '.join(summary)}.",
            user=current_user,
            property=item,
        )
    db.commit()
    db.refresh(item)
    return _property_read(item, storage, current_user)


def _unpublish_before_delete(db: Session, api: ZonapropApi, item: Property) -> None:
    """Un aviso que queda online sin propiedad no se podría bajar desde el CRM: se baja antes."""
    publication = zp.get_publication(db, item.id)
    if publication is None or publication.status == "offline":
        return
    account = zp.get_account(db)
    if account is None or not settings.zonaprop_enabled:
        if publication.status in zp.LIVE_STATUSES:
            # Sin credenciales no se puede bajar, y borrando se perdería el registro del aviso.
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="La propiedad tiene un aviso en Zonaprop y la integración no está configurada: "
                       "no se puede despublicar. Configurala y despublicá el aviso antes de eliminarla.",
            )
        return
    try:
        zp.unpublish(api, publication, account)
    except PortalError as exc:
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"No se pudo despublicar de Zonaprop antes de eliminarla: {exc}",
        ) from exc


@router.delete("/{property_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_property(
    property_id: int,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    google: GoogleApi = Depends(get_google_api),
    zonaprop: ZonapropApi = Depends(get_zonaprop_api),
    admin: User = Depends(require_admin),
) -> None:
    item = _get_property_or_404(db, property_id)
    _unpublish_before_delete(db, zonaprop, item)
    keys = [key for image in item.images for key in image.storage_keys()]
    remove_events_where(db, google, Visit.property_id == item.id)
    log_activity(
        db,
        kind="propiedad_eliminada",
        description=f"Se eliminó la propiedad {item.address} ({item.city}).",
        user=admin,
    )
    db.delete(item)
    db.commit()
    _delete_files(storage, keys)


# ---------------------------------------------------------------------------
# Galería
# ---------------------------------------------------------------------------


def _read_limited(upload: UploadFile, max_bytes: int) -> bytes:
    chunks, total = [], 0
    while chunk := upload.file.read(READ_CHUNK):
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"'{upload.filename}' supera el máximo de {settings.max_image_mb} MB",
            )
        chunks.append(chunk)
    return b"".join(chunks)


@router.post("/{property_id}/images", response_model=list[PropertyImageRead], status_code=status.HTTP_201_CREATED)
def upload_images(
    property_id: int,
    files: list[UploadFile] = File(..., description="Una o más fotos (JPG, PNG, WEBP o HEIC)"),
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    current_user: User = Depends(get_current_user),
) -> list[PropertyImageRead]:
    item = _editable_property_or_404(db, property_id, current_user, lock=True)

    if len(files) > settings.max_images_per_upload:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Podés subir hasta {settings.max_images_per_upload} fotos por vez",
        )
    if len(item.images) + len(files) > settings.max_images_per_property:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Una propiedad admite hasta {settings.max_images_per_property} fotos",
        )

    # Se procesa y guarda de a una foto (la memoria no crece con la tanda). Si cualquiera falla,
    # se deshace la transacción y se borra del storage lo ya subido: todo o nada.
    max_bytes = settings.max_image_mb * 1024 * 1024
    next_position = (item.images[-1].position + 1) if item.images else 0
    saved_keys: list[str] = []
    try:
        for offset, upload in enumerate(files):
            try:
                result = process_image(_read_limited(upload, max_bytes))
            except ImageProcessingError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST, detail=f"'{upload.filename}': {exc}"
                ) from exc
            prefix = f"properties/{item.id}/{uuid4().hex}"
            keys = {
                "original": f"{prefix}/original.{result.original_ext}",
                "large": f"{prefix}/large.webp",
                "thumb": f"{prefix}/thumb.webp",
            }
            storage.save(keys["original"], result.original, result.original_content_type)
            saved_keys.append(keys["original"])
            for name in ("large", "thumb"):
                storage.save(keys[name], result.variants[name], "image/webp")
                saved_keys.append(keys[name])

            db.add(
                PropertyImage(
                    property_id=item.id,
                    position=next_position + offset,
                    original_key=keys["original"],
                    large_key=keys["large"],
                    thumb_key=keys["thumb"],
                    content_type=result.original_content_type,
                    size_bytes=len(result.original),
                    width=result.width,
                    height=result.height,
                )
            )
        zp.mark_outdated(db, item.id)
        db.commit()
    except Exception:
        db.rollback()
        _delete_files(storage, saved_keys)
        raise

    db.refresh(item)
    return [_image_read(image, storage) for image in item.images]


@router.put("/{property_id}/images/order", response_model=list[PropertyImageRead])
def reorder_images(
    property_id: int,
    payload: ImageOrderRequest,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    current_user: User = Depends(get_current_user),
) -> list[PropertyImageRead]:
    """Recibe todos los ids de la galería en el orden deseado. El primero queda como portada."""
    item = _editable_property_or_404(db, property_id, current_user, lock=True)
    by_id = {image.id: image for image in item.images}
    if sorted(payload.image_ids) != sorted(by_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Hay que enviar todos los ids de la galería, sin repetir",
        )

    for position, image_id in enumerate(payload.image_ids):
        by_id[image_id].position = position
    zp.mark_outdated(db, item.id)
    db.commit()
    db.refresh(item)
    return [_image_read(image, storage) for image in item.images]


@router.post("/{property_id}/images/{image_id}/cover", response_model=list[PropertyImageRead])
def set_cover_image(
    property_id: int,
    image_id: int,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    current_user: User = Depends(get_current_user),
) -> list[PropertyImageRead]:
    item = _editable_property_or_404(db, property_id, current_user, lock=True)
    if image_id not in {image.id for image in item.images}:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Foto no encontrada")

    ordered = sorted(item.images, key=lambda image: (image.id != image_id, image.position))
    for position, image in enumerate(ordered):
        image.position = position
    zp.mark_outdated(db, item.id)
    db.commit()
    db.refresh(item)
    return [_image_read(image, storage) for image in item.images]


@router.delete("/{property_id}/images/{image_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_image(
    property_id: int,
    image_id: int,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    current_user: User = Depends(get_current_user),
) -> None:
    item = _editable_property_or_404(db, property_id, current_user, lock=True)
    image = next((image for image in item.images if image.id == image_id), None)
    if image is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Foto no encontrada")

    keys = image.storage_keys()
    item.images.remove(image)
    for position, remaining in enumerate(item.images):
        remaining.position = position
    zp.mark_outdated(db, item.id)
    db.commit()
    _delete_files(storage, keys)
