from app.models.client import Client


def _new(api, first="Mariana", phone="+54 11 5555-1111", **extra):
    response = api.post("/api/clients", json={"first_name": first, "phone": phone, **extra})
    assert response.status_code == 201, response.text
    return response.json()


def test_create_and_list_clients(client, admin_user):
    payload = {
        "first_name": "Mariana",
        "last_name": "Lopez",
        "email": "mariana@example.com",
        "phone": "+54 11 5555-1111",
        "client_type": "comprador",
        "status": "activo",
        "source": "zonaprop",
        "notes": "Busca departamento en Palermo",
    }

    create_response = client.post("/api/clients", json=payload)
    assert create_response.status_code == 201
    created = create_response.json()
    assert created["first_name"] == "Mariana"
    assert created["owner"] == {"id": admin_user.id, "name": admin_user.name}
    assert created["shared_with"] == []

    list_response = client.get("/api/clients?q=mariana&status=activo")
    assert list_response.status_code == 200
    data = list_response.json()
    assert data["total"] == 1
    assert data["items"][0]["email"] == "mariana@example.com"


def test_only_name_and_phone_are_required(client):
    created = _new(client, first="  Pedro ", phone=" 1155556666 ")
    assert created["first_name"] == "Pedro"
    assert created["last_name"] == ""
    assert created["phone"] == "1155556666"
    assert created["client_type"] == "comprador"
    assert created["source"] == "web"

    assert client.post("/api/clients", json={"phone": "1155556666"}).status_code == 422
    assert client.post("/api/clients", json={"first_name": "Pedro"}).status_code == 422
    assert client.post("/api/clients", json={"first_name": "   ", "phone": "1155556666"}).status_code == 422
    assert client.post("/api/clients", json={"first_name": "Pedro", "phone": "      "}).status_code == 422
    # No se pueden vaciar con un PATCH.
    assert client.patch(f"/api/clients/{created['id']}", json={"first_name": ""}).status_code == 422
    kept = client.patch(f"/api/clients/{created['id']}", json={"phone": None}).json()
    assert kept["phone"] == "1155556666"


def test_only_buyer_and_tenant_types_and_new_sources(client):
    for client_type in ("comprador", "inquilino"):
        assert _new(client, client_type=client_type)["client_type"] == client_type
    for source in ("web", "zonaprop", "facebook", "whatsapp", "referido"):
        assert _new(client, source=source)["source"] == source
    for client_type in ("vendedor", "inversionista"):
        assert client.post(
            "/api/clients", json={"first_name": "X", "phone": "1155550000", "client_type": client_type}
        ).status_code == 422
    for source in ("portal", "walk_in", "otro"):
        assert client.post(
            "/api/clients", json={"first_name": "X", "phone": "1155550000", "source": source}
        ).status_code == 422
    assert client.get("/api/clients?client_type=vendedor").status_code == 422


def test_update_and_delete_client(client):
    record = _new(client, first="Julian", client_type="inquilino", source="referido")

    update_response = client.patch(
        f"/api/clients/{record['id']}",
        json={"status": "activo", "notes": "Quiere alquilar un PH"},
    )
    assert update_response.status_code == 200
    assert update_response.json()["status"] == "activo"

    assert client.delete(f"/api/clients/{record['id']}").status_code == 204
    assert client.get(f"/api/clients/{record['id']}").status_code == 404


def test_each_user_sees_only_own_clients(client, employee_client, admin_user):
    mine = _new(employee_client, first="DelEmpleado")
    theirs = _new(client, first="DelAdmin")

    employee_list = employee_client.get("/api/clients").json()
    assert [item["first_name"] for item in employee_list["items"]] == ["DelEmpleado"]
    # Un cliente ajeno es como si no existiera.
    assert employee_client.get(f"/api/clients/{theirs['id']}").status_code == 404
    assert employee_client.patch(f"/api/clients/{theirs['id']}", json={"notes": "x"}).status_code == 404
    assert employee_client.delete(f"/api/clients/{theirs['id']}").status_code == 404
    assert employee_client.get("/api/clients?scope=all").status_code == 403

    # El admin también arranca viendo solo los suyos, y puede pedir todos.
    admin_list = client.get("/api/clients").json()
    assert [item["first_name"] for item in admin_list["items"]] == ["DelAdmin"]
    everyone = client.get("/api/clients?scope=all").json()
    assert everyone["total"] == 2
    assert client.get(f"/api/clients/{mine['id']}").status_code == 200

    # El dueño puede borrar su cliente.
    assert employee_client.delete(f"/api/clients/{mine['id']}").status_code == 204


def test_owner_shares_client_with_coworker(client, employee_client, admin_user, employee_user):
    shared = _new(client, first="Compartido", last_name="Gómez")

    response = client.put(f"/api/clients/{shared['id']}/shares", json={"user_ids": [employee_user.id]})
    assert response.status_code == 200
    assert response.json()["shared_with"] == [{"id": employee_user.id, "name": employee_user.name}]

    # El compañero lo ve, lo edita y le carga cosas, pero no lo comparte ni lo borra.
    assert [item["id"] for item in employee_client.get("/api/clients").json()["items"]] == [shared["id"]]
    assert employee_client.patch(f"/api/clients/{shared['id']}", json={"notes": "Llamé"}).status_code == 200
    assert employee_client.put(f"/api/clients/{shared['id']}/shares", json={"user_ids": []}).status_code == 403
    assert employee_client.delete(f"/api/clients/{shared['id']}").status_code == 403

    history = client.get("/api/activities", params={"client_id": shared["id"]}).json()["items"]
    # La edición del empleado también queda en el historial (sin el contenido de las notas).
    assert history[0]["kind"] == "cliente_actualizado" and history[0]["description"].endswith("cambió notas.")
    history = [item for item in history if item["kind"] == "cliente_compartido"]
    assert f"compartido con {employee_user.name}" in history[0]["description"]

    # Dejar de compartir: vuelve a ser solo del dueño.
    response = client.put(f"/api/clients/{shared['id']}/shares", json={"user_ids": []})
    assert response.json()["shared_with"] == []
    assert employee_client.get(f"/api/clients/{shared['id']}").status_code == 404
    history = client.get("/api/activities", params={"client_id": shared["id"], "kind": "cliente_compartido"}).json()["items"]
    assert f"ya no se comparte con {employee_user.name}" in history[0]["description"]


def test_share_validates_users(client, db, admin_user, employee_user):
    shared = _new(client)
    url = f"/api/clients/{shared['id']}/shares"
    assert client.put(url, json={"user_ids": [9999]}).status_code == 422
    employee_user.is_active = False
    db.commit()
    assert client.put(url, json={"user_ids": [employee_user.id]}).status_code == 422
    # Compartir con uno mismo se ignora.
    assert client.put(url, json={"user_ids": [admin_user.id]}).json()["shared_with"] == []


def test_relations_follow_client_visibility(client, employee_client, employee_user):
    """Intereses, visitas, propuestas e historial de un cliente ajeno no se ven ni se tocan."""
    theirs = _new(client, first="Ajeno")
    prop = client.post(
        "/api/properties",
        json={"address": "Av. Siempre Viva 742", "operation_type": "venta", "property_type": "casa", "price": 100000},
    ).json()
    base = {"client_id": theirs["id"], "property_id": prop["id"]}
    interest = client.post("/api/interests", json=base).json()
    proposal = client.post("/api/proposals", json={**base, "amount": 90000}).json()
    visit = client.post("/api/visits", json={**base, "scheduled_at": "2030-01-10T15:00:00-03:00"}).json()

    assert employee_client.get("/api/interests", params={"property_id": prop["id"]}).json()["total"] == 0
    assert employee_client.get("/api/proposals", params={"property_id": prop["id"]}).json()["total"] == 0
    assert employee_client.get("/api/visits", params={"property_id": prop["id"]}).json()["total"] == 0
    assert employee_client.get("/api/activities", params={"client_id": theirs["id"]}).json()["total"] == 0
    assert employee_client.patch(f"/api/interests/{interest['id']}", json={"level": "alto"}).status_code == 404
    assert employee_client.patch(f"/api/proposals/{proposal['id']}", json={"status": "aceptada"}).status_code == 404
    assert employee_client.get(f"/api/visits/{visit['id']}").status_code == 404
    assert employee_client.post("/api/interests", json=base).status_code == 422
    assert employee_client.post(
        "/api/activities", json={"kind": "nota", "description": "x", "client_id": theirs["id"]}
    ).status_code == 422

    # Una visita asignada al empleado la ve aunque el cliente no sea suyo.
    client.patch(f"/api/visits/{visit['id']}", json={"assigned_to_id": employee_user.id})
    assert employee_client.get(f"/api/visits/{visit['id']}").status_code == 200
    agenda = employee_client.get("/api/visits", params={"assigned_to": employee_user.id}).json()
    assert [item["id"] for item in agenda["items"]] == [visit["id"]]

    # Al compartirle el cliente, ve todo lo relacionado.
    client.put(f"/api/clients/{theirs['id']}/shares", json={"user_ids": [employee_user.id]})
    assert employee_client.get("/api/interests", params={"property_id": prop["id"]}).json()["total"] == 1
    assert employee_client.get("/api/proposals", params={"property_id": prop["id"]}).json()["total"] == 1


def test_dashboard_counts_only_my_clients(client, employee_client):
    _new(client, first="Uno")
    _new(client, first="Dos")
    _new(employee_client, first="Tres")
    assert employee_client.get("/api/dashboard").json()["summary"]["clients"] == 1
    assert client.get("/api/dashboard").json()["summary"]["clients"] == 2


def _prop(api, address):
    response = api.post(
        "/api/properties",
        json={"address": address, "operation_type": "venta", "property_type": "casa", "price": 100000},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_owner_client_links_existing_properties(client, employee_client):
    first = _prop(client, "Av. Uno 100")
    second = _prop(client, "Av. Dos 200")

    owner = _new(client, first="Rosa", client_type="propietario", property_ids=[first["id"]])
    assert [item["address"] for item in owner["owned_properties"]] == ["Av. Uno 100"]
    detail = client.get(f"/api/properties/{first['id']}").json()
    assert detail["owner_client"]["id"] == owner["id"]
    assert detail["owner_client"]["name"] == "Rosa"

    # Filtro de propietarios.
    _new(client, first="Comprador")
    owners = client.get("/api/clients", params={"client_type": "propietario"}).json()
    assert [item["first_name"] for item in owners["items"]] == ["Rosa"]

    # Reemplaza la lista: suma la segunda y suelta la primera.
    updated = client.patch(f"/api/clients/{owner['id']}", json={"property_ids": [second["id"]]}).json()
    assert [item["address"] for item in updated["owned_properties"]] == ["Av. Dos 200"]
    assert client.get(f"/api/properties/{first['id']}").json()["owner_client"] is None
    kinds = [item["kind"] for item in client.get("/api/activities", params={"client_id": owner["id"]}).json()["items"]]
    assert kinds.count("propietario_asignado") == 2 and kinds.count("propietario_quitado") == 1

    # Una propiedad no puede tener dos propietarios.
    other = client.post(
        "/api/clients",
        json={"first_name": "Otro", "phone": "1155557777", "client_type": "propietario", "property_ids": [second["id"]]},
    )
    assert other.status_code == 422
    assert other.json()["detail"][0]["loc"] == ["body", "property_ids"]

    # Solo los propietarios tienen propiedades; si deja de serlo se desvinculan.
    buyer = client.post(
        "/api/clients", json={"first_name": "X", "phone": "1155558888", "property_ids": [first["id"]]}
    )
    assert buyer.status_code == 422
    changed = client.patch(f"/api/clients/{owner['id']}", json={"client_type": "comprador"}).json()
    assert changed["owned_properties"] == []
    assert client.get(f"/api/properties/{second['id']}").json()["owner_client"] is None

    # Un propietario ajeno no se muestra en la propiedad.
    client.patch(f"/api/clients/{owner['id']}", json={"client_type": "propietario", "property_ids": [first["id"]]})
    assert employee_client.get(f"/api/properties/{first['id']}").json()["owner_client"] is None

    # Si se borra el propietario, la propiedad queda sin propietario (no se borra).
    assert client.delete(f"/api/clients/{owner['id']}").status_code == 204
    assert client.get(f"/api/properties/{first['id']}").json()["owner_client"] is None


def test_clients_require_authentication(anon_client):
    assert anon_client.get("/api/clients").status_code == 401
    assert anon_client.post("/api/clients", json={}).status_code == 401
