"""Comandos de mantenimiento.

    python -m app.cli create-admin                 # usa ADMIN_EMAIL / ADMIN_PASSWORD / ADMIN_NAME del .env
    python -m app.cli create-admin --email a@b.com --name "Ana"   # pide la contraseña por consola
"""

import argparse
import getpass
import sys
from datetime import UTC, datetime, timedelta

from pydantic import ValidationError
from sqlalchemy import func, select

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.client import Client
from app.models.crm import Activity, Interest, Proposal, Visit
from app.models.property import Property
from app.models.user import User
from app.schemas.auth import UserCreate
from app.schemas.property import STATUS_BY_OPERATION
from app.services.crm import LOCAL_TZ, client_name, ensure_interest, local_text, log_activity, money_text


def create_admin(email: str | None, name: str | None) -> int:
    email = (email or settings.admin_email).lower()
    name = name or settings.admin_name
    password = settings.admin_password if email == settings.admin_email.lower() else getpass.getpass("Contraseña: ")

    # Mismas reglas que un alta por la API (email válido, nombre, contraseña de 8 a 72 bytes).
    try:
        data = UserCreate(email=email, name=name, password=password, role="admin")
    except ValidationError as exc:
        for error in exc.errors():
            print(f"{'.'.join(map(str, error['loc']))}: {error['msg']}", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        if db.scalar(select(User.id).where(func.lower(User.email) == email)) is not None:
            print(f"Ya existe un usuario con el email {email}; no se modificó nada.")
            return 0
        db.add(
            User(
                email=data.email.lower(),
                name=data.name,
                hashed_password=hash_password(data.password),
                role="admin",
                is_active=True,
            )
        )
        db.commit()
    print(f"Administrador {email} creado.")
    return 0


def seed_demo() -> int:
    """Carga 12 propiedades de ejemplo en Buenos Aires para probar los filtros en desarrollo."""
    demo_properties = [
        {
            "address": "Av. Corrientes 1234, CABA",
            "operation_type": "venta",
            "property_type": "departamento",
            "status": "disponible",
            "price": 95000,
            "currency": "USD",
            "bedrooms": 2,
            "bathrooms": 1,
            "area_m2": 55,
            "description": "Departamento luminoso a metros de la Avenida Corrientes.",
        },
        {
            "address": "Av. Santa Fe 3456, CABA",
            "operation_type": "venta",
            "property_type": "casa",
            "status": "reservada",
            "price": 320000,
            "currency": "USD",
            "bedrooms": 4,
            "bathrooms": 3,
            "area_m2": 220,
            "description": "Casa con jardín y cochera para dos autos.",
        },
        {
            "address": "Calle Lavalle 789, CABA",
            "operation_type": "venta",
            "property_type": "ph",
            "status": "vendida",
            "price": 185000,
            "currency": "USD",
            "bedrooms": 3,
            "bathrooms": 2,
            "area_m2": 120,
            "description": "PH reciclado con patio interno y terraza.",
        },
        {
            "address": "Av. del Libertador 5678, CABA",
            "operation_type": "venta",
            "property_type": "terreno",
            "status": "pausada",
            "price": 120000,
            "currency": "USD",
            "bedrooms": 0,
            "bathrooms": 1,
            "area_m2": 400,
            "description": "Terreno apto construcción en zona residencial.",
        },
        {
            "address": "Av. Callao 234, CABA",
            "operation_type": "alquiler",
            "property_type": "departamento",
            "status": "disponible",
            "price": 450000,
            "currency": "ARS",
            "bedrooms": 1,
            "bathrooms": 1,
            "area_m2": 45,
            "description": "Monoambiente amplio con balcón al frente.",
        },
        {
            "address": "Calle Gorriti 890, CABA",
            "operation_type": "alquiler",
            "property_type": "casa",
            "status": "alquilada",
            "price": 900000,
            "currency": "ARS",
            "bedrooms": 5,
            "bathrooms": 3,
            "area_m2": 260,
            "description": "Casa familiar con quincho y fondo verde.",
        },
        {
            "address": "Av. Rivadavia 4567, CABA",
            "operation_type": "alquiler",
            "property_type": "local",
            "status": "reservada",
            "price": 600000,
            "currency": "ARS",
            "bedrooms": 0,
            "bathrooms": 1,
            "area_m2": 90,
            "description": "Local a la calle con vidriera y depósito.",
        },
        {
            "address": "Av. Belgrano 123, CABA",
            "operation_type": "alquiler",
            "property_type": "oficina",
            "status": "pausada",
            "price": 800000,
            "currency": "ARS",
            "bedrooms": 0,
            "bathrooms": 2,
            "area_m2": 150,
            "description": "Oficina en edificio corporativo con seguridad.",
        },
        {
            "address": "Calle Thames 678, CABA",
            "operation_type": "alquiler_temporal",
            "property_type": "departamento",
            "status": "disponible",
            "price": 550000,
            "currency": "ARS",
            "bedrooms": 2,
            "bathrooms": 1,
            "area_m2": 60,
            "description": "Departamento amoblado ideal para estadías cortas.",
        },
        {
            "address": "Av. Scalabrini Ortiz 901, CABA",
            "operation_type": "alquiler_temporal",
            "property_type": "departamento",
            "status": "alquilada",
            "price": 500000,
            "currency": "ARS",
            "bedrooms": 1,
            "bathrooms": 1,
            "area_m2": 40,
            "description": "Un ambiente equipado en zona comercial.",
        },
        {
            "address": "Av. Córdoba 2345, CABA",
            "operation_type": "venta",
            "property_type": "oficina",
            "status": "disponible",
            "price": 210000,
            "currency": "USD",
            "bedrooms": 0,
            "bathrooms": 2,
            "area_m2": 200,
            "description": "Oficina lista para usar en pleno centro.",
        },
        {
            "address": "Calle Nicaragua 321, CABA",
            "operation_type": "alquiler_temporal",
            "property_type": "ph",
            "status": "disponible",
            "price": 750000,
            "currency": "ARS",
            "bedrooms": 3,
            "bathrooms": 2,
            "area_m2": 110,
            "description": "PH con patio y parrilla para alquiler temporario.",
        },
    ]

    with SessionLocal() as db:
        user_ids = list(
            db.scalars(select(User.id).where(User.is_active.is_(True)).order_by(User.id))
        )
        if not user_ids:
            print(
                "No hay usuarios activos: creá uno con `create-admin` antes de cargar el demo.",
                file=sys.stderr,
            )
            return 1

        existing = set(db.scalars(select(Property.address)))
        created = 0
        skipped = 0
        for index, data in enumerate(demo_properties):
            assert data["status"] in STATUS_BY_OPERATION[data["operation_type"]]
            if data["address"] in existing:
                skipped += 1
                continue
            db.add(Property(**data, created_by_id=user_ids[index % len(user_ids)]))
            existing.add(data["address"])
            created += 1
        db.commit()

        _seed_relations(db, [data["address"] for data in demo_properties])

    print(f"Propiedades cargadas: {created}. Salteadas por ya existir: {skipped}.")
    return 0


def _seed_relations(db, demo_addresses: list[str]) -> None:
    """Carga clientes y relaciones de ejemplo (intereses, visitas, propuestas y actividades).

    Solo usa las propiedades de ejemplo (por dirección), para no colgar datos falsos de
    propiedades reales de la base.
    """
    demo_clients = [
        {
            "first_name": "Lucía",
            "last_name": "Fernández",
            "email": "lucia.fernandez@example.com",
            "phone": "+5491123456789",
            "client_type": "comprador",
            "status": "activo",
            "source": "zonaprop",
            "notes": "Busca un dos ambientes luminoso para mudarse con su pareja.",
        },
        {
            "first_name": "Martín",
            "last_name": "Gómez",
            "email": "martin.gomez@example.com",
            "phone": "+5491145678901",
            "client_type": "inquilino",
            "status": "activo",
            "source": "referido",
            "notes": "Necesita alquilar cerca del subte para ir a la facultad.",
        },
        {
            "first_name": "Sofía",
            "last_name": "Rodríguez",
            "email": "sofia.rodriguez@example.com",
            "phone": "+5491167890123",
            "client_type": "comprador",
            "status": "activo",
            "source": "zonaprop",
            "notes": "Compra para renta y prefiere zonas céntricas.",
        },
        {
            "first_name": "Diego",
            "last_name": "Pereyra",
            "email": "diego.pereyra@example.com",
            "phone": "+5491189012345",
            "client_type": "comprador",
            "status": "activo",
            "source": "referido",
            "notes": "Busca casa con patio para su familia.",
        },
    ]

    # Cada cliente de ejemplo le pertenece a un usuario activo (rotando), como si lo hubiera cargado.
    owners = list(db.scalars(select(User.id).where(User.is_active.is_(True)).order_by(User.id)))
    clients: list[Client] = []
    clients_created = 0
    for index, data in enumerate(demo_clients):
        client = db.scalar(select(Client).where(Client.phone == data["phone"]))
        if client is None:
            client = Client(**data, owner_id=owners[index % len(owners)] if owners else None)
            db.add(client)
            db.flush()
            clients_created += 1
        clients.append(client)

    properties = list(
        db.scalars(select(Property).where(Property.address.in_(demo_addresses)).order_by(Property.id))
    )
    users = list(db.scalars(select(User).where(User.is_active.is_(True)).order_by(User.id)))
    if not properties or not users:
        db.commit()
        print(
            f"Relaciones cargadas: {clients_created} clientes, 0 intereses, 0 visitas, "
            "0 propuestas, 0 notas."
        )
        return

    interests_created = 0
    level_pairs = [("alto", "medio"), ("medio", "bajo"), ("alto", "bajo"), ("medio", "alto")]
    for index, client in enumerate(clients):
        existing_interest = db.scalar(select(Interest.id).where(Interest.client_id == client.id).limit(1))
        if existing_interest is not None:
            continue
        owner = users[index % len(users)]
        picks = (properties[(index * 2) % len(properties)], properties[(index * 2 + 1) % len(properties)])
        for item, level in zip(picks, level_pairs[index % len(level_pairs)]):
            interest = ensure_interest(db, client, item, owner)
            interest.level = level
            if level == "medio":
                interests_created += 1
                continue
            log_activity(
                db,
                kind="interes_actualizado",
                description=f"Interés de {client_name(client)} en {item.address}: medio → {level}.",
                user=owner,
                client=client,
                property=item,
            )
            interests_created += 1
    db.flush()

    client_ids = [client.id for client in clients]
    visits_created = 0
    existing_visit = db.scalar(select(Visit.id).where(Visit.client_id.in_(client_ids)).limit(1))
    if existing_visit is None:
        now_local = datetime.now(LOCAL_TZ)
        future_slots = [
            (1, 10, 0),
            (2, 12, 30),
            (3, 15, 0),
            (4, 11, 30),
            (5, 16, 0),
            (6, 13, 30),
        ]
        past_slots = [
            (-2, 11, 0, "Le gustó el departamento; va a consultar con el banco."),
            (-5, 15, 30, "Quedó conforme y pidió una segunda visita con la familia."),
        ]
        for index, (offset, hour, minute) in enumerate(future_slots):
            client = clients[index % len(clients)]
            item = properties[(index + 2) % len(properties)]
            assignee = users[index % len(users)]
            scheduled_local = (now_local + timedelta(days=offset)).replace(
                hour=hour, minute=minute, second=0, microsecond=0
            )
            ensure_interest(db, client, item, assignee)
            db.add(
                Visit(
                    client_id=client.id,
                    property_id=item.id,
                    assigned_to_id=assignee.id,
                    created_by_id=assignee.id,
                    scheduled_at=scheduled_local.astimezone(UTC),
                    duration_minutes=60,
                    status="programada",
                )
            )
            log_activity(
                db,
                kind="visita_programada",
                description=(
                    f"Visita de {client_name(client)} a {item.address} programada para el "
                    f"{local_text(scheduled_local)} (responsable: {assignee.name})."
                ),
                user=assignee,
                client=client,
                property=item,
            )
            visits_created += 1

        for index, (offset, hour, minute, feedback) in enumerate(past_slots):
            client = clients[(index + len(future_slots)) % len(clients)]
            item = properties[(index + len(future_slots) + 2) % len(properties)]
            assignee = users[(index + len(future_slots)) % len(users)]
            scheduled_local = (now_local + timedelta(days=offset)).replace(
                hour=hour, minute=minute, second=0, microsecond=0
            )
            ensure_interest(db, client, item, assignee)
            db.add(
                Visit(
                    client_id=client.id,
                    property_id=item.id,
                    assigned_to_id=assignee.id,
                    created_by_id=assignee.id,
                    scheduled_at=scheduled_local.astimezone(UTC),
                    duration_minutes=60,
                    status="realizada",
                    feedback=feedback,
                )
            )
            log_activity(
                db,
                kind="visita_programada",
                description=(
                    f"Visita de {client_name(client)} a {item.address} programada para el "
                    f"{local_text(scheduled_local)} (responsable: {assignee.name})."
                ),
                user=assignee,
                client=client,
                property=item,
            )
            visits_created += 1
    db.flush()

    proposals_created = 0
    existing_proposal = db.scalar(select(Proposal.id).where(Proposal.client_id.in_(client_ids)).limit(1))
    if existing_proposal is None:
        demo_proposals = [
            (
                clients[0],
                properties[0],
                92000.0,
                "USD",
                "pendiente",
                "Oferta inicial por debajo del valor de lista.",
            ),
            (
                clients[1],
                properties[4 % len(properties)],
                430000.0,
                "ARS",
                "contraoferta",
                "El propietario pidió mejorar el monto.",
            ),
            (
                clients[2],
                properties[10 % len(properties)],
                205000.0,
                "USD",
                "rechazada",
                "La oferta no llegó al mínimo aceptado.",
            ),
        ]
        for index, (client, item, amount, currency, proposal_status, notes) in enumerate(demo_proposals):
            owner = users[index % len(users)]
            ensure_interest(db, client, item, owner)
            db.add(
                Proposal(
                    client_id=client.id,
                    property_id=item.id,
                    amount=amount,
                    currency=currency,
                    status=proposal_status,
                    notes=notes,
                    created_by_id=owner.id,
                )
            )
            log_activity(
                db,
                kind="propuesta_creada",
                description=(
                    f"Propuesta de {client_name(client)} por {item.address}: {money_text(amount, currency)}."
                ),
                user=owner,
                client=client,
                property=item,
            )
            proposals_created += 1
    db.flush()

    notes_created = 0
    existing_note = db.scalar(
        select(Activity.id)
        .where(Activity.client_id.in_(client_ids), Activity.kind.in_(("nota", "llamada", "whatsapp")))
        .limit(1)
    )
    if existing_note is None:
        demo_activities = [
            ("nota", clients[0], properties[0], "Le quedó el dato del escribano para la semana que viene."),
            (
                "llamada",
                clients[1],
                properties[4 % len(properties)],
                "Me confirmó que puede visitar el sábado a la mañana.",
            ),
            (
                "whatsapp",
                clients[2],
                properties[10 % len(properties)],
                "Le pasé las fotos actualizadas y los gastos de escritura.",
            ),
        ]
        for index, (kind, client, item, description) in enumerate(demo_activities):
            log_activity(
                db,
                kind=kind,
                description=description,
                user=users[index % len(users)],
                client=client,
                property=item,
            )
            notes_created += 1

    db.commit()
    print(
        f"Relaciones cargadas: {clients_created} clientes, {interests_created} intereses, "
        f"{visits_created} visitas, {proposals_created} propuestas, {notes_created} notas."
    )


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    admin = sub.add_parser("create-admin", help="Crea un usuario administrador")
    admin.add_argument("--email")
    admin.add_argument("--name")
    sub.add_parser("seed-demo", help="Carga propiedades de ejemplo para probar los filtros")
    args = parser.parse_args()

    if args.command == "create-admin":
        return create_admin(args.email, args.name)
    if args.command == "seed-demo":
        return seed_demo()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
