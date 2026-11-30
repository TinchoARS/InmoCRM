"""Backend aislado para los tests de punta a punta (Playwright).

Usa la conexión de Postgres del .env pero con otra base, `crm_e2e`, que se borra y se vuelve a
crear en cada corrida (nunca toca la base de desarrollo). Fotos en backend/uploads-e2e, Google
Calendar apagado y puerto 8001. Lo levanta Playwright solo (frontend/playwright.config.ts):

    .venv/Scripts/python scripts/e2e_server.py
"""

import importlib
import os
import secrets
import shutil
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

E2E_DATABASE = "crm_e2e"
PORT = int(os.environ.get("E2E_API_PORT", "8001"))
FRONTEND_URL = os.environ.get("E2E_FRONTEND_URL", "http://localhost:3001")

# Usuarios de prueba: solo existen en la base e2e. Los mismos datos están en frontend/e2e/users.ts.
E2E_USERS = [
    {"email": "admin-e2e@zorba.com", "name": "Admin E2E", "role": "admin", "password": "e2e-admin-pass"},
    {"email": "empleado-e2e@zorba.com", "name": "Empleada E2E", "role": "empleado", "password": "e2e-empleado-pass"},
]


def _recreate_database() -> str:
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url

    from app.core.config import settings

    base = make_url(settings.database_url)
    if not base.drivername.startswith("postgresql"):
        raise SystemExit("Los tests e2e necesitan Postgres (DATABASE_URL del .env).")
    if base.database == E2E_DATABASE:
        raise SystemExit("La base de desarrollo no puede llamarse como la de e2e.")
    engine = create_engine(base, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{E2E_DATABASE}" WITH (FORCE)'))
            connection.execute(text(f'CREATE DATABASE "{E2E_DATABASE}"'))
    finally:
        engine.dispose()
    return base.set(database=E2E_DATABASE).render_as_string(hide_password=False)


def _seed() -> None:
    from app.core.security import hash_password
    from app.db.session import SessionLocal
    from app.models.user import User

    with SessionLocal() as db:
        for user in E2E_USERS:
            db.add(
                User(
                    email=user["email"],
                    name=user["name"],
                    role=user["role"],
                    hashed_password=hash_password(user["password"]),
                    is_active=True,
                )
            )
        db.commit()


def main() -> None:
    database_url = _recreate_database()
    uploads = BACKEND_DIR / "uploads-e2e"
    shutil.rmtree(uploads, ignore_errors=True)
    os.environ.update(
        DATABASE_URL=database_url,
        # Clave propia en cada corrida: un token de los e2e nunca sirve contra el backend de
        # desarrollo (que comparte .env y podría tener usuarios con los mismos ids).
        SECRET_KEY=secrets.token_urlsafe(48),
        # El asistente no llama a ningún proveedor real en los e2e.
        ASSISTANT_PROVIDER="",
        UPLOADS_DIR=str(uploads),
        STORAGE_BACKEND="local",
        GOOGLE_CLIENT_ID="",
        GOOGLE_CLIENT_SECRET="",
        FRONTEND_URL=FRONTEND_URL,
        CORS_ORIGINS=f'["{FRONTEND_URL}"]',
    )
    # La configuración ya se leyó del .env: se vuelve a cargar con la base e2e antes de importar
    # el resto de la app.
    import app.core.config

    importlib.reload(app.core.config)

    from alembic import command
    from alembic.config import Config

    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")
    _seed()

    import uvicorn

    from app.main import app

    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
