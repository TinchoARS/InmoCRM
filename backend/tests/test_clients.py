from app.models.client import Client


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


def test_employee_can_edit_but_not_delete_client(employee_client, db):
    record = Client(first_name="Ana", last_name="Gomez", phone="+54 11 5555-3333", client_type="comprador")
    db.add(record)
    db.commit()

    assert employee_client.patch(f"/api/clients/{record.id}", json={"notes": "Llamar"}).status_code == 200
    assert employee_client.delete(f"/api/clients/{record.id}").status_code == 403


def test_clients_require_authentication(anon_client):
    assert anon_client.get("/api/clients").status_code == 401
    assert anon_client.post("/api/clients", json={}).status_code == 401
