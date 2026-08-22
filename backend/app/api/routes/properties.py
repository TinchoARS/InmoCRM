from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import db_session
from app.models.property import Property
from app.schemas.property import PropertyListResponse, PropertyRead

router = APIRouter()

UPLOAD_DIR = Path(__file__).resolve().parents[3] / "uploads" / "properties"
ALLOWED_IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}


def _save_cover_image(image: UploadFile | None) -> str | None:
    if image is None or not image.filename:
        return None

    extension = ALLOWED_IMAGE_TYPES.get(image.content_type or "")
    if extension is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La imagen debe ser JPG, PNG o WEBP",
        )

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}{extension}"
    destination = UPLOAD_DIR / filename

    with destination.open("wb") as buffer:
        buffer.write(image.file.read())

    return f"/uploads/properties/{filename}"


def _property_payload(
    *,
    title: str,
    address: str,
    city: str,
    operation_type: str,
    property_type: str,
    status_value: str,
    price: float | None,
    currency: str,
    bedrooms: int | None,
    bathrooms: int | None,
    area_m2: float | None,
    description: str | None,
) -> dict[str, object | None]:
    return {
        "title": title.strip(),
        "address": address.strip(),
        "city": city.strip(),
        "operation_type": operation_type,
        "property_type": property_type,
        "status": status_value,
        "price": price,
        "currency": currency,
        "bedrooms": bedrooms,
        "bathrooms": bathrooms,
        "area_m2": area_m2,
        "description": description.strip() if description else None,
    }


def _apply_filters(
    query,
    *,
    q: str | None,
    status_value: str | None,
    operation_type: str | None,
    property_type: str | None,
):
    if q:
        term = f"%{q.strip()}%"
        query = query.where(
            or_(
                Property.title.ilike(term),
                Property.address.ilike(term),
                Property.city.ilike(term),
            )
        )

    if status_value:
        query = query.where(Property.status == status_value)

    if operation_type:
        query = query.where(Property.operation_type == operation_type)

    if property_type:
        query = query.where(Property.property_type == property_type)

    return query


@router.get("", response_model=PropertyListResponse)
def list_properties(
    db: Session = Depends(db_session),
    q: str | None = Query(default=None, description="Buscar por título, dirección o ciudad"),
    status_value: str | None = Query(default=None, alias="status"),
    operation_type: str | None = Query(default=None),
    property_type: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PropertyListResponse:
    base_query = select(Property)
    filtered_query = _apply_filters(
        base_query,
        q=q,
        status_value=status_value,
        operation_type=operation_type,
        property_type=property_type,
    )

    total = db.scalar(select(func.count()).select_from(filtered_query.subquery())) or 0
    items = db.scalars(
        filtered_query.order_by(Property.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return PropertyListResponse(
        items=[PropertyRead.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=PropertyRead, status_code=status.HTTP_201_CREATED)
def create_property(
    title: str = Form(...),
    address: str = Form(...),
    city: str = Form("Buenos Aires"),
    operation_type: str = Form(...),
    property_type: str = Form(...),
    status_value: str = Form("disponible", alias="status"),
    price: float | None = Form(None),
    currency: str = Form("USD"),
    bedrooms: int | None = Form(None),
    bathrooms: int | None = Form(None),
    area_m2: float | None = Form(None),
    description: str | None = Form(None),
    cover_image: UploadFile | None = File(None),
    db: Session = Depends(db_session),
) -> PropertyRead:
    property_item = Property(
        **_property_payload(
            title=title,
            address=address,
            city=city,
            operation_type=operation_type,
            property_type=property_type,
            status_value=status_value,
            price=price,
            currency=currency,
            bedrooms=bedrooms,
            bathrooms=bathrooms,
            area_m2=area_m2,
            description=description,
        ),
        cover_image_url=_save_cover_image(cover_image),
    )
    db.add(property_item)
    db.commit()
    db.refresh(property_item)
    return PropertyRead.model_validate(property_item)


@router.get("/{property_id}", response_model=PropertyRead)
def get_property(property_id: int, db: Session = Depends(db_session)) -> PropertyRead:
    property_item = db.get(Property, property_id)
    if property_item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Propiedad no encontrada")
    return PropertyRead.model_validate(property_item)


@router.patch("/{property_id}", response_model=PropertyRead)
def update_property(
    property_id: int,
    title: str = Form(...),
    address: str = Form(...),
    city: str = Form("Buenos Aires"),
    operation_type: str = Form(...),
    property_type: str = Form(...),
    status_value: str = Form("disponible", alias="status"),
    price: float | None = Form(None),
    currency: str = Form("USD"),
    bedrooms: int | None = Form(None),
    bathrooms: int | None = Form(None),
    area_m2: float | None = Form(None),
    description: str | None = Form(None),
    cover_image: UploadFile | None = File(None),
    db: Session = Depends(db_session),
) -> PropertyRead:
    property_item = db.get(Property, property_id)
    if property_item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Propiedad no encontrada")

    updates = _property_payload(
        title=title,
        address=address,
        city=city,
        operation_type=operation_type,
        property_type=property_type,
        status_value=status_value,
        price=price,
        currency=currency,
        bedrooms=bedrooms,
        bathrooms=bathrooms,
        area_m2=area_m2,
        description=description,
    )
    for field, value in updates.items():
        setattr(property_item, field, value)

    cover_image_url = _save_cover_image(cover_image)
    if cover_image_url:
        property_item.cover_image_url = cover_image_url

    db.add(property_item)
    db.commit()
    db.refresh(property_item)
    return PropertyRead.model_validate(property_item)


@router.delete("/{property_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_property(property_id: int, db: Session = Depends(db_session)) -> None:
    property_item = db.get(Property, property_id)
    if property_item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Propiedad no encontrada")

    db.delete(property_item)
    db.commit()
