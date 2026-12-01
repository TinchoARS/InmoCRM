"""Consultas que llegan por los portales: cada una se guarda una sola vez y entra al CRM como
cliente (nuevo o existente), con su interés por la propiedad y una actividad con el mensaje.
Es común a todos los portales."""

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.client import Client
from app.models.crm import Interest
from app.models.portal import PortalLead, PortalPublication
from app.models.property import Property
from app.services.crm import client_name, log_activity

PORTAL_NAMES = {"zonaprop": "Zonaprop", "argenprop": "Argenprop"}

# Tipos de contacto de Zonaprop (idTipoContacto).
CONTACT_TYPES = {
    1: "Consulta",
    2: "Pidió que lo llamen",
    3: "Pidió agendar una visita",
    6: "Vio los datos de contacto",
    10: "Contactó por WhatsApp",
    12: "Pidió una tasación",
    15: "Pidió agendar una visita",
}

LISTING_CODE = re.compile(r"^crm-(\d+)$")


@dataclass
class IncomingLead:
    portal: str
    external_id: str
    name: str
    email: str | None = None
    phone: str | None = None
    message: str | None = None
    listing_code: str | None = None
    contact_type: int | None = None
    received_at: datetime | None = None
    payload: dict[str, Any] = field(default_factory=dict)


def contact_type_label(contact_type: int | None) -> str:
    return CONTACT_TYPES.get(contact_type or 0, "Consulta")


def _digits(value: str | None) -> str:
    return re.sub(r"\D", "", value or "")


def _same_phone(a: str, b: str) -> bool:
    """Compara los últimos dígitos: +54 9 11 5555-1234 y 11 5555 1234 son el mismo número."""
    size = 10 if len(a) >= 10 and len(b) >= 10 else 8
    return len(a) >= 8 and len(b) >= 8 and a[-size:] == b[-size:]


def find_client(db: Session, email: str | None, phone: str | None) -> Client | None:
    if email:
        client = db.scalars(
            select(Client).where(func.lower(Client.email) == email.strip().lower()).order_by(Client.id).limit(1)
        ).first()
        if client is not None:
            return client
    digits = _digits(phone)
    if len(digits) < 8:
        return None
    # Pocos miles de clientes como mucho: se comparan los dígitos en Python (el teléfono se guarda
    # como lo escribió cada usuario, con espacios y guiones).
    for client_id, client_phone in db.execute(select(Client.id, Client.phone).order_by(Client.id)):
        if _same_phone(digits, _digits(client_phone)):
            return db.get(Client, client_id)
    return None


def find_property(db: Session, portal: str, listing_code: str | None) -> Property | None:
    if not listing_code:
        return None
    publication = db.scalars(
        select(PortalPublication).where(
            PortalPublication.portal == portal, PortalPublication.listing_code == listing_code
        )
    ).first()
    if publication is not None:
        return publication.property
    match = LISTING_CODE.match(listing_code)
    return db.get(Property, int(match.group(1))) if match else None


def _split_name(name: str) -> tuple[str, str]:
    parts = name.split(maxsplit=1)
    return parts[0][:80], (parts[1] if len(parts) > 1 else "")[:80]


def import_lead(db: Session, lead: IncomingLead) -> PortalLead | None:
    """Guarda la consulta y la vuelca al CRM. Devuelve None si ya estaba (o si otra request la
    guardó al mismo tiempo). Hace commit."""
    exists = db.scalar(
        select(PortalLead.id).where(PortalLead.portal == lead.portal, PortalLead.external_id == lead.external_id)
    )
    if exists:
        return None

    portal_name = PORTAL_NAMES.get(lead.portal, lead.portal.capitalize())
    name = " ".join((lead.name or "").split()) or f"Consulta de {portal_name}"
    email = (lead.email or "").strip() or None
    phone = (lead.phone or "").strip() or None
    item = find_property(db, lead.portal, lead.listing_code)
    received_at = lead.received_at or datetime.now(timezone.utc)

    client = find_client(db, email, phone)
    if client is None:
        first_name, last_name = _split_name(name)
        renting = item is not None and item.operation_type.startswith("alquiler")
        client = Client(
            first_name=first_name,
            last_name=last_name,
            email=email[:255] if email else None,
            phone=(phone or "")[:30],
            client_type="inquilino" if renting else "comprador",
            status="prospecto",
            source=lead.portal,
            # Lo atiende quien cargó la propiedad; sin propiedad lo ve solo un admin.
            owner_id=item.created_by_id if item is not None else None,
        )
        db.add(client)
        db.flush()
        log_activity(
            db,
            kind="cliente_creado",
            description=f"Se creó el cliente {client_name(client)} desde una consulta de {portal_name}.",
            user=None,
            client=client,
            occurred_at=received_at,
        )
    else:
        # Completa lo que falte, sin pisar datos cargados a mano.
        if email and not client.email:
            client.email = email[:255]
        if phone and not client.phone:
            client.phone = phone[:30]

    if item is not None:
        interest = db.scalars(
            select(Interest).where(Interest.client_id == client.id, Interest.property_id == item.id)
        ).first()
        if interest is None:
            # En un savepoint: si otra consulta del mismo cliente lo crea al mismo tiempo, choca solo
            # el interés (ya existe) y esta consulta se guarda igual.
            try:
                with db.begin_nested():
                    db.add(Interest(client_id=client.id, property_id=item.id, level="medio",
                                    notes=f"Consulta desde {portal_name}"))
            except IntegrityError:
                pass

    action = contact_type_label(lead.contact_type)
    about = f" por {item.address}" if item is not None else ""
    text = f": “{lead.message.strip()[:500]}”" if lead.message and lead.message.strip() else "."
    log_activity(
        db,
        kind="consulta_portal",
        description=f"{action} desde {portal_name}{about}{text}",
        user=None,
        client=client,
        property=item,
        occurred_at=received_at,
    )

    record = PortalLead(
        portal=lead.portal,
        external_id=lead.external_id[:40],
        contact_type=lead.contact_type,
        listing_code=(lead.listing_code or None) and lead.listing_code[:60],
        property_id=item.id if item is not None else None,
        client_id=client.id,
        name=name[:160],
        email=email[:255] if email else None,
        phone=phone[:40] if phone else None,
        message=lead.message,
        received_at=received_at,
        payload=lead.payload,
    )
    db.add(record)
    try:
        db.commit()
    except IntegrityError:
        # Otra request (la consulta periódica o el callback) la guardó primero.
        db.rollback()
        return None
    return record
