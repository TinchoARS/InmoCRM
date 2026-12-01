"""Fixtures compartidos: base SQLite en memoria, storage en carpeta temporal y clientes HTTP
autenticados como admin, como empleado o sin sesión."""

import os

# Los tests no dependen del .env local: clave propia y suficientemente larga.
os.environ.setdefault("SECRET_KEY", "clave-de-tests-" + "x" * 32)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models.client  # noqa: F401 - registra los modelos en Base.metadata
import app.models.property  # noqa: F401
import app.models.crm  # noqa: F401
import app.models.google_calendar  # noqa: F401
import app.models.assistant  # noqa: F401
import app.models.portal  # noqa: F401
from app.api.deps import db_session
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.main import app
from app.models.user import User
from app.services.storage import LocalStorage, get_storage

engine = create_engine(
    "sqlite+pysqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


@event.listens_for(engine, "connect")
def _enable_sqlite_fk(dbapi_connection, _record):
    dbapi_connection.execute("PRAGMA foreign_keys=ON")


TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

ADMIN_PASSWORD = "admin-pass-123"
EMPLOYEE_PASSWORD = "empleado-pass-123"


@pytest.fixture(autouse=True)
def _without_local_google(monkeypatch):
    """Google Calendar arranca apagado aunque el .env local tenga credenciales; los tests que lo
    necesitan lo prenden con el fixture `google`."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "google_client_id", None)
    monkeypatch.setattr(settings, "google_client_secret", None)
    monkeypatch.setattr(settings, "google_token_key", None)
    # Lo mismo con Zonaprop: los tests que la usan la prenden con el fixture `zonaprop`.
    monkeypatch.setattr(settings, "zonaprop_client_id", None)
    monkeypatch.setattr(settings, "zonaprop_client_secret", None)
    monkeypatch.setattr(settings, "zonaprop_callback_secret", None)
    monkeypatch.setattr(settings, "zonaprop_integrator", None)
    monkeypatch.setattr(settings, "public_media_base_url", None)


@pytest.fixture()
def db():
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def storage(tmp_path):
    return LocalStorage(tmp_path / "uploads")


@pytest.fixture()
def admin_user(db):
    user = User(email="admin@zorba.com", name="Admin", hashed_password=hash_password(ADMIN_PASSWORD), role="admin")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture()
def employee_user(db):
    user = User(
        email="empleado@zorba.com",
        name="Empleado",
        hashed_password=hash_password(EMPLOYEE_PASSWORD),
        role="empleado",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture()
def anon_client(db, storage):
    def override_db_session():
        yield db

    app.dependency_overrides[db_session] = override_db_session
    app.dependency_overrides[get_storage] = lambda: storage
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _bearer(user: User) -> dict[str, str]:
    token, _ = create_access_token(user_id=user.id, role=user.role, token_version=user.token_version)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def client(anon_client, admin_user):
    """Cliente autenticado como admin (el caso más común en los tests)."""
    anon_client.headers.update(_bearer(admin_user))
    return anon_client


@pytest.fixture()
def employee_client(db, storage, employee_user):
    def override_db_session():
        yield db

    app.dependency_overrides[db_session] = override_db_session
    app.dependency_overrides[get_storage] = lambda: storage
    with TestClient(app, headers=_bearer(employee_user)) as test_client:
        yield test_client
    app.dependency_overrides.clear()
