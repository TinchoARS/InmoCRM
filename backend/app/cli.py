"""Comandos de mantenimiento.

    python -m app.cli create-admin                 # usa ADMIN_EMAIL / ADMIN_PASSWORD / ADMIN_NAME del .env
    python -m app.cli create-admin --email a@b.com --name "Ana"   # pide la contraseña por consola
"""

import argparse
import getpass
import sys

from pydantic import ValidationError
from sqlalchemy import func, select

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.property import Property
from app.models.user import User
from app.schemas.auth import UserCreate
from app.schemas.property import STATUS_BY_OPERATION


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

    print(f"Propiedades cargadas: {created}. Salteadas por ya existir: {skipped}.")
    return 0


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
