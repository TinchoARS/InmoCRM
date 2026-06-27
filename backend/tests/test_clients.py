import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import db_session
from app.db.base import Base
from app.main import app
from app.models.client import Client

SQLALCHEMY_DATABASE_URL = "sqlite+pysqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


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
def client(db):
    def override_db_session():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[db_session] = override_db_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_create_and_list_clients(client):
    payload = {
        "first_name": "Mariana",
        "last_name": "Lopez",
        "email": "mariana@example.com",
        "phone": "+54 11 5555-1111",
        "client_type": "comprador",
        "status": "activo",
        "source": "web",
        "notes": "Busca departamento en Palermo",
    }

    create_response = client.post("/api/clients", json=payload)
    assert create_response.status_code == 201
    created = create_response.json()
    assert created["first_name"] == "Mariana"

    list_response = client.get("/api/clients?q=mariana&status=activo")
    assert list_response.status_code == 200
    data = list_response.json()
    assert data["total"] == 1
    assert data["items"][0]["email"] == "mariana@example.com"


def test_update_and_delete_client(client, db):
    record = Client(
        first_name="Julian",
        last_name="Perez",
        email="julian@example.com",
        phone="+54 11 5555-2222",
        client_type="vendedor",
        status="prospecto",
        source="referido",
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    update_response = client.patch(
        f"/api/clients/{record.id}",
        json={"status": "activo", "notes": "Quiere vender PH"},
    )
    assert update_response.status_code == 200
    assert update_response.json()["status"] == "activo"

    delete_response = client.delete(f"/api/clients/{record.id}")
    assert delete_response.status_code == 204

    get_response = client.get(f"/api/clients/{record.id}")
    assert get_response.status_code == 404
