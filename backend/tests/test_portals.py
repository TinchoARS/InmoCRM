"""Publicación en Zonaprop y consultas de portales, contra una API de Zonaprop simulada."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.api.routes import portal_hooks
from app.core.config import settings
from app.main import app
from app.models.client import Client
from app.models.crm import Activity, Interest
from app.models.portal import PortalAccount, PortalLead, PortalPublication
from app.models.property import Property, PropertyImage
from app.services.portals import zonaprop as zp_service
from app.services.portals.zonaprop_api import PortalError, get_zonaprop_api

AGENCY = "inmo-test"
SECRET = "secreto-del-callback-123"
DESCRIPTION = "Departamento luminoso al frente, con balcón corrido, cocina integrada y lavadero."


class FakeZonaprop:
    def __init__(self):
        self.listings: dict[str, dict] = {}
        self.available = {"SIMPLE": 5, "DESTACADO": 0}
        self.agency_codes = [AGENCY]
        self.message_rows: list[dict] = []
        self.message_calls = 0
        self.fail: PortalError | None = None
        self.fail_messages = False
        self.upsert_result: dict | None = None
        self.unpublish_result: dict | None = None
        self.unpublished: list[str] = []
        self.agency_calls = 0
        self.since_seen: list = []
        self.callbacks: tuple | None = None

    def _check(self):
        if self.fail:
            raise self.fail

    def property_types(self):
        return [{"id": "1", "categoria": "Casa"}, {"id": "2", "categoria": "Departamento"}, {"id": "3", "categoria": "PH"}]

    def characteristics(self, property_type_id):
        # Sin CFT7 (cocheras): ese dato no se manda.
        return [{"id": "CFT1", "alias": ["PRINCIPALES|AMBIENTES"]}, {"id": "CFT2"}, {"id": "CFT3"},
                {"id": "CFT100"}, {"id": "CFT101"}, {"id": "CON1"}]

    def operations(self):
        return ["VENTA", "ALQUILER", "ALQUILER_TEMPORARIO"]

    def plans(self):
        return ["SIMPLE", "DESTACADO"]

    def locations(self, parent_id=None):
        if parent_id is None:
            return [{"id": "V1-B-1", "nombre": "Capital Federal", "nombreCompleto": "Capital Federal"}]
        return [{"id": "V1-C-10", "nombre": "Palermo", "nombreCompleto": "Palermo, Capital Federal"}]

    def locations_at(self, latitude, longitude):
        return [{"id": "V1-C-10", "nombre": "Palermo", "nombreCompleto": "Palermo, Capital Federal"}]

    def agencies(self):
        self.agency_calls += 1
        self._check()
        return [{"codigoInmobiliaria": code} for code in self.agency_codes]

    def availability(self, agency_code):
        return dict(self.available)

    def upsert_listing(self, agency_code, listing_code, body):
        self._check()
        self.listings[listing_code] = body
        return self.upsert_result or {
            "idAviso": 999,
            "codigoAviso": listing_code,
            "estado": "ONLINE",
            "errors": [],
            "warnings": [{"messageCode": "WARN-0207", "messageText": "El aviso no tiene planos"}],
            "informacion": [],
        }

    def unpublish_listing(self, agency_code, listing_code):
        self._check()
        self.unpublished.append(listing_code)
        return self.unpublish_result or {"estado": "OFFLINE", "informacion": [{"messageCode": "I-ELIM", "messageText": "El aviso se elimino."}]}

    def listing_status(self, agency_code, listing_code):
        return {"estado": "ONLINE", "idAvisoNavplat": 999, "statusImagenes": [{"error": "404 al descargar"}]}

    def messages(self, agency_code, since, page):
        self.message_calls += 1
        self.since_seen.append(since)
        if self.fail_messages:
            raise PortalError("No se pudo conectar con Zonaprop. Probá más tarde.")
        rows = self.message_rows[page * 100:(page + 1) * 100]
        return {"content": rows, "size": 100, "number": page, "total": len(self.message_rows)} if rows else None

    def configure_callbacks(self, url, secret, events):
        self.callbacks = (url, secret, events)


@pytest.fixture()
def zonaprop(monkeypatch):
    monkeypatch.setattr(settings, "zonaprop_client_id", "id-de-prueba")
    monkeypatch.setattr(settings, "zonaprop_client_secret", "secreto-de-prueba")
    monkeypatch.setattr(settings, "zonaprop_callback_secret", SECRET)
    monkeypatch.setattr(settings, "zonaprop_integrator", "integrador-crm")
    monkeypatch.setattr(portal_hooks, "_last_activation_check", float("-inf"))
    fake = FakeZonaprop()
    app.dependency_overrides[get_zonaprop_api] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_zonaprop_api, None)


def _account(db, *, associated=True):
    account = PortalAccount(
        portal="zonaprop",
        agency_code=AGENCY,
        contact_name="Inmobiliaria de prueba",
        contact_email="ventas@example.com",
        contact_phone="+54 11 4000-0000",
        default_plan="SIMPLE",
        associated=associated,
    )
    db.add(account)
    db.commit()
    return account


def _property(db, user, *, images=2, **overrides):
    fields = dict(
        address="Gorriti 4500",
        city="Buenos Aires",
        operation_type="venta",
        property_type="departamento",
        status="disponible",
        price=150000,
        currency="USD",
        bedrooms=2,
        bathrooms=1,
        rooms=3,
        area_m2=70,
        covered_area_m2=62.5,
        garages=1,
        description=DESCRIPTION,
        created_by_id=user.id,
    )
    fields.update(overrides)
    item = Property(**fields)
    db.add(item)
    db.flush()
    for position in range(images):
        db.add(PropertyImage(
            property_id=item.id, position=position, original_key=f"properties/{item.id}/{position}/original.jpg",
            large_key=f"properties/{item.id}/{position}/large.webp", thumb_key=f"properties/{item.id}/{position}/thumb.webp",
            content_type="image/jpeg", size_bytes=1000, width=1600, height=1200,
        ))
    db.commit()
    db.refresh(item)
    return item


def _publish(client, item, **body):
    return client.put(f"/api/properties/{item.id}/portals/zonaprop", json={"location_id": "V1-C-10",
                                                                           "location_name": "Palermo", **body})


# ---------------------------------------------------------------------------------------------
# Cuenta
# ---------------------------------------------------------------------------------------------


def test_account_is_admin_only_and_changing_code_resets_association(client, employee_client, zonaprop):
    payload = {"agency_code": AGENCY, "contact_name": "Ventas", "contact_email": "ventas@example.com",
               "contact_phone": "+54 11 4000-0000", "default_plan": "SIMPLE"}
    assert employee_client.put("/api/portals/zonaprop", json=payload).status_code == 403

    response = client.put("/api/portals/zonaprop", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["configured"] and not body["associated"]
    assert body["login_script_url"] == f"https://login-open.navent.com/integrador-crm/{AGENCY}.js"
    assert body["callbacks_ready"] is True

    verified = client.post("/api/portals/zonaprop/verify").json()
    assert verified["associated"] is True and verified["last_error"] is None

    changed = client.put("/api/portals/zonaprop", json={**payload, "agency_code": "otra-sucursal"}).json()
    assert changed["associated"] is False
    not_yet = client.post("/api/portals/zonaprop/verify").json()
    assert not_yet["associated"] is False and "todavía no autorizó" in not_yet["last_error"]


def test_account_rejects_invalid_code(client, zonaprop):
    response = client.put("/api/portals/zonaprop", json={
        "agency_code": "con espacios", "contact_name": "X", "contact_email": "a@example.com", "contact_phone": "1144445555",
    })
    assert response.status_code == 422


def test_activation_push_only_triggers_verification(anon_client, db, zonaprop):
    _account(db, associated=False)
    assert anon_client.get("/api/portal-hooks/zonaprop/activation", params={"codigo": "otro"}).status_code == 200
    db.expire_all()
    assert db.scalars(select(PortalAccount)).one().associated is False

    assert anon_client.get("/api/portal-hooks/zonaprop/activation", params={"codigo": AGENCY}).status_code == 200
    db.expire_all()
    assert db.scalars(select(PortalAccount)).one().associated is True


def test_activation_push_is_rate_limited(anon_client, db, zonaprop):
    _account(db, associated=False)
    zonaprop.agency_codes = []  # todavía no autorizó
    for _ in range(3):
        assert anon_client.get("/api/portal-hooks/zonaprop/activation", params={"codigo": AGENCY}).status_code == 200
    assert zonaprop.agency_calls == 1


def test_agency_code_cannot_change_with_live_listings(client, db, admin_user, zonaprop):
    _account(db)
    item = _property(db, admin_user)
    assert _publish(client, item).status_code == 200
    payload = {"agency_code": "otra-inmo", "contact_name": "Ventas", "contact_email": "ventas@example.com",
               "contact_phone": "+54 11 4000-0000", "default_plan": "SIMPLE"}
    response = client.put("/api/portals/zonaprop", json=payload)
    assert response.status_code == 409
    assert "Hay 1 aviso publicado" in response.json()["detail"]

    assert client.delete(f"/api/properties/{item.id}/portals/zonaprop").status_code == 200
    changed = client.put("/api/portals/zonaprop", json=payload).json()
    assert changed["agency_code"] == "otra-inmo" and changed["associated"] is False


def test_options_and_locations(client, db, zonaprop):
    _account(db)
    options = client.get("/api/portals/zonaprop/options").json()
    assert {"name": "SIMPLE", "available": 5} in options["plans"]
    assert {"id": "2", "name": "Departamento"} in options["property_types"]

    assert client.get("/api/portals/zonaprop/locations").json()[0]["id"] == "V1-B-1"
    children = client.get("/api/portals/zonaprop/locations", params={"parent_id": "V1-B-1"}).json()
    assert children == [{"id": "V1-C-10", "name": "Palermo", "full_name": "Palermo, Capital Federal"}]
    assert client.get("/api/portals/zonaprop/locations", params={"parent_id": "../x"}).status_code == 422
    at = client.get("/api/portals/zonaprop/locations/at", params={"lat": -34.58, "lng": -58.43}).json()
    assert at[0]["id"] == "V1-C-10"


def test_catalogs_need_credentials(client):
    assert client.get("/api/portals/zonaprop/options").status_code == 503
    assert client.get("/api/portals/zonaprop").json()["enabled"] is False


def test_callbacks_setup(client, db, zonaprop):
    _account(db)
    assert client.post("/api/portals/zonaprop/callbacks", json={"url": "http://inseguro.com/x"}).status_code == 422
    response = client.post("/api/portals/zonaprop/callbacks", json={"url": "https://crm.example.com/api/portal-hooks/zonaprop/callback"})
    assert response.status_code == 200
    assert zonaprop.callbacks == ("https://crm.example.com/api/portal-hooks/zonaprop/callback", SECRET, ["CONTACTO_MENSAJE"])


# ---------------------------------------------------------------------------------------------
# Publicación
# ---------------------------------------------------------------------------------------------


def test_publish_builds_listing_from_property(client, db, admin_user, zonaprop):
    _account(db)
    item = _property(db, admin_user)

    status = client.get(f"/api/properties/{item.id}/portals").json()[0]
    assert status["problems"] == []
    assert status["draft"]["property_type_id"] == "2"  # sugerido por nombre
    assert status["draft"]["title"] == "Departamento en venta · 3 ambientes · Buenos Aires"
    assert any("fotos están en este equipo" in warning for warning in status["warnings"])

    response = _publish(client, item)
    assert response.status_code == 200, response.text
    publication = response.json()["publication"]
    assert publication["status"] == "online"
    assert publication["portal_listing_id"] == "999"
    assert publication["plan"] == "SIMPLE"
    assert publication["messages"][0] == {"type": "warning", "code": "WARN-0207", "text": "El aviso no tiene planos"}

    body = zonaprop.listings[f"crm-{item.id}"]
    assert body["publicador"]["codigoInmobiliaria"] == AGENCY
    assert body["tipoDePropiedad"] == {"idTipo": "2"}
    assert body["localizacion"] == {"idUbicacion": "V1-C-10", "direccion": "Gorriti 4500"}
    assert body["precios"] == [{"operacion": "VENTA", "monto": "150000", "moneda": "USD"}]
    features = {row["id"]: row.get("valor", row.get("idValor")) for row in body["caracteristicas"]}
    assert features == {"CFT1": "3", "CFT2": "2", "CFT3": "1", "CFT100": "70", "CFT101": "62.50", "CON1": "M2"}
    assert [image["urlImagenOriginal"] for image in body["multimedia"]["imagenes"]] == [
        f"http://localhost:3000/media/properties/{item.id}/0/original.jpg",
        f"http://localhost:3000/media/properties/{item.id}/1/original.jpg",
    ]
    activity = db.scalars(select(Activity).where(Activity.kind == "publicacion_portal")).one()
    assert activity.description == "Se publicó en Zonaprop la propiedad Gorriti 4500 (plan SIMPLE)."


def test_publish_uses_public_media_base_and_coordinates(client, db, admin_user, zonaprop, monkeypatch):
    monkeypatch.setattr(settings, "public_media_base_url", "https://crm.example.com")
    _account(db)
    item = _property(db, admin_user, latitude=-34.58, longitude=-58.43, operation_type="alquiler_temporal", currency="ARS")
    status = client.get(f"/api/properties/{item.id}/portals").json()[0]
    assert not any("fotos" in warning for warning in status["warnings"])

    assert _publish(client, item, title="Dos ambientes con balcón").status_code == 200
    body = zonaprop.listings[f"crm-{item.id}"]
    assert body["titulo"] == "Dos ambientes con balcón"
    # Mandar el título vacío vuelve al automático.
    assert client.put(f"/api/properties/{item.id}/portals/zonaprop", json={"title": ""}).status_code == 200
    assert zonaprop.listings[f"crm-{item.id}"]["titulo"].startswith("Departamento en alquiler temporario")
    body = zonaprop.listings[f"crm-{item.id}"]
    assert body["localizacion"]["latitud"] == "-34.58" and body["localizacion"]["muestraMapa"] == "APROXIMADO"
    assert body["precios"][0]["operacion"] == "ALQUILER_TEMPORARIO"
    assert body["multimedia"]["imagenes"][0]["urlImagenOriginal"].startswith("https://crm.example.com/media/")


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"description": "Corta"}, "al menos 50 caracteres"),
        ({"price": None}, "Falta el precio"),
        ({"status": "vendida"}, "está vendida"),
        ({"images": 0}, "al menos una foto"),
    ],
)
def test_publish_requires_complete_property(client, db, admin_user, zonaprop, overrides, message):
    _account(db)
    item = _property(db, admin_user, **overrides)
    response = _publish(client, item)
    assert response.status_code == 409
    assert message in response.json()["detail"]
    assert db.scalars(select(PortalPublication)).first() is None


def test_publish_requires_associated_account_and_choices(client, db, admin_user, zonaprop):
    item = _property(db, admin_user)
    assert "Falta cargar los datos de la cuenta" in _publish(client, item).json()["detail"]

    account = _account(db, associated=False)
    assert "todavía no autorizó" in _publish(client, item).json()["detail"]

    account.associated = True
    db.commit()
    response = client.put(f"/api/properties/{item.id}/portals/zonaprop", json={})
    assert response.status_code == 422
    assert "Elegí la ubicación" in response.json()["detail"]


def test_publish_needs_credentials(client, db, admin_user):
    item = _property(db, admin_user)
    status = client.get(f"/api/properties/{item.id}/portals").json()[0]
    assert status["enabled"] is False
    assert "no está configurada en el servidor" in status["problems"][0]
    assert _publish(client, item).status_code == 409


def test_only_editors_can_publish(employee_client, db, admin_user, zonaprop):
    _account(db)
    item = _property(db, admin_user)
    assert employee_client.get(f"/api/properties/{item.id}/portals").json()[0]["can_manage"] is False
    assert _publish(employee_client, item).status_code == 403


def test_no_credits_blocks_first_publication(client, db, admin_user, zonaprop):
    _account(db)
    item = _property(db, admin_user)
    response = _publish(client, item, plan="DESTACADO")
    assert response.status_code == 409
    assert "No quedan avisos disponibles del plan DESTACADO" in response.json()["detail"]
    assert db.scalars(select(PortalPublication)).first() is None
    assert zonaprop.listings == {}


def test_portal_errors_are_kept_on_the_publication(client, db, admin_user, zonaprop):
    _account(db)
    item = _property(db, admin_user)
    zonaprop.fail = PortalError(
        "Zonaprop respondió un error al publicar el aviso: Ubicación inválida",
        messages=[{"type": "error", "code": "ERR-0301", "text": "Ubicación inválida"}],
    )
    response = _publish(client, item)
    assert response.status_code == 502
    publication = client.get(f"/api/properties/{item.id}/portals").json()[0]["publication"]
    assert publication["status"] == "error"
    assert publication["messages"] == [{"type": "error", "code": "ERR-0301", "text": "Ubicación inválida"}]

    # Errores dentro de una respuesta 200.
    zonaprop.fail = None
    zonaprop.upsert_result = {"estado": "OFFLINE", "errors": [{"messageCode": "ERR-0502", "messageText": "Sin créditos"}]}
    publication = _publish(client, item).json()["publication"]
    assert publication["status"] == "error" and publication["last_error"] == "Sin créditos"
    assert db.scalars(select(Activity).where(Activity.kind == "publicacion_portal")).first() is None


def test_rejected_update_keeps_the_live_listing(client, db, admin_user, zonaprop):
    _account(db)
    item = _property(db, admin_user)
    assert _publish(client, item).status_code == 200
    assert client.patch(f"/api/properties/{item.id}", json={"price": 140000}).status_code == 200

    zonaprop.upsert_result = {"estado": "OFFLINE", "errors": [{"messageCode": "ERR-0105", "messageText": "Precio inválido"}]}
    publication = client.put(f"/api/properties/{item.id}/portals/zonaprop", json={}).json()["publication"]
    # Sigue publicado el aviso anterior: no pasa a "error" y conserva los cambios sin enviar.
    assert publication["status"] == "online"
    assert publication["last_error"] == "Precio inválido" and publication["outdated"] is True
    descriptions = db.scalars(select(Activity.description).where(Activity.kind == "publicacion_portal")).all()
    assert not any("actualizó" in text for text in descriptions)


def test_processing_listing_is_live(client, db, admin_user, zonaprop):
    _account(db)
    item = _property(db, admin_user)
    zonaprop.upsert_result = {"idAviso": 999, "estado": "EN_ESPERA", "errors": []}
    assert _publish(client, item).json()["publication"]["status"] == "procesando"

    # Un cambio mientras se procesa también queda pendiente de enviar.
    assert client.patch(f"/api/properties/{item.id}", json={"price": 140000}).status_code == 200
    assert client.get(f"/api/properties/{item.id}/portals").json()[0]["publication"]["outdated"] is True

    # Reenviarlo no consume otro aviso del plan; si falla, sigue en proceso.
    zonaprop.available = {"SIMPLE": 0}
    zonaprop.fail = PortalError("No se pudo conectar con Zonaprop. Probá más tarde.")
    assert client.put(f"/api/properties/{item.id}/portals/zonaprop", json={}).status_code == 502
    assert client.get(f"/api/properties/{item.id}/portals").json()[0]["publication"]["status"] == "procesando"
    zonaprop.fail = None
    zonaprop.upsert_result = None
    publication = client.put(f"/api/properties/{item.id}/portals/zonaprop", json={}).json()["publication"]
    assert publication["status"] == "online" and publication["outdated"] is False


def test_property_changes_mark_listing_outdated_until_updated(client, db, admin_user, zonaprop):
    _account(db)
    item = _property(db, admin_user)
    assert _publish(client, item).status_code == 200

    assert client.patch(f"/api/properties/{item.id}", json={"price": 140000}).status_code == 200
    publication = client.get(f"/api/properties/{item.id}/portals").json()[0]["publication"]
    assert publication["outdated"] is True

    # Actualizar no vuelve a pedir la ubicación ni consume créditos.
    zonaprop.available = {"SIMPLE": 0}
    response = client.put(f"/api/properties/{item.id}/portals/zonaprop", json={})
    assert response.status_code == 200
    assert response.json()["publication"]["outdated"] is False
    assert zonaprop.listings[f"crm-{item.id}"]["precios"][0]["monto"] == "140000"
    descriptions = db.scalars(select(Activity.description).where(Activity.kind == "publicacion_portal")).all()
    assert "Se actualizó en Zonaprop la propiedad Gorriti 4500 (plan SIMPLE)." in descriptions


def test_unpublish_refresh_and_delete(client, db, admin_user, zonaprop):
    _account(db)
    item = _property(db, admin_user)
    assert client.delete(f"/api/properties/{item.id}/portals/zonaprop").status_code == 409
    assert _publish(client, item).status_code == 200

    refreshed = client.post(f"/api/properties/{item.id}/portals/zonaprop/refresh").json()["publication"]
    assert refreshed["checked_at"] is not None
    assert {"type": "warning", "code": "IMAGEN", "text": "Una foto no se pudo descargar: 404 al descargar"} in refreshed["messages"]

    unpublished = client.delete(f"/api/properties/{item.id}/portals/zonaprop").json()["publication"]
    assert unpublished["status"] == "offline" and unpublished["unpublished_at"] is not None
    assert zonaprop.unpublished == [f"crm-{item.id}"]

    # Borrar una propiedad publicada la baja primero del portal; si el portal falla, no se borra.
    assert _publish(client, item).status_code == 200
    zonaprop.fail = PortalError("No se pudo conectar con Zonaprop. Probá más tarde.")
    response = client.delete(f"/api/properties/{item.id}")
    assert response.status_code == 502
    zonaprop.fail = None
    assert client.delete(f"/api/properties/{item.id}").status_code == 204
    assert zonaprop.unpublished == [f"crm-{item.id}", f"crm-{item.id}"]


def test_unpublish_rejected_inside_a_200_keeps_the_listing(client, db, admin_user, zonaprop):
    _account(db)
    item = _property(db, admin_user)
    assert _publish(client, item).status_code == 200
    zonaprop.unpublish_result = {"estado": "ONLINE", "errors": [{"messageCode": "ERR-0900", "messageText": "Aviso bloqueado"}]}
    response = client.delete(f"/api/properties/{item.id}/portals/zonaprop")
    assert response.status_code == 502 and "Aviso bloqueado" in response.json()["detail"]
    publication = client.get(f"/api/properties/{item.id}/portals").json()[0]["publication"]
    assert publication["status"] == "online" and publication["last_error"] == "Aviso bloqueado"
    # Tampoco se puede borrar la propiedad mientras el aviso siga online.
    assert client.delete(f"/api/properties/{item.id}").status_code == 502
    db.expire_all()
    assert db.get(Property, item.id) is not None


def test_property_with_live_listing_is_not_deleted_without_portal_setup(client, db, admin_user, zonaprop, monkeypatch):
    _account(db)
    item = _property(db, admin_user)
    assert _publish(client, item).status_code == 200
    monkeypatch.setattr(settings, "zonaprop_client_id", "")
    response = client.delete(f"/api/properties/{item.id}")
    assert response.status_code == 409 and "integración no está configurada" in response.json()["detail"]
    db.expire_all()
    assert db.scalars(select(PortalPublication)).one().status == "online"


# ---------------------------------------------------------------------------------------------
# Consultas
# ---------------------------------------------------------------------------------------------


def _message(external_id, **fields):
    return {"idMensaje": external_id, "nombre": "Lucía Gómez", "email": None, "telefono": None,
            "textoMensaje": "Hola, ¿sigue disponible?", "fecha": "2026-12-01T10:30:00", "idContactoAccion": 1, **fields}


def test_sync_leads_creates_clients_interests_and_activities(client, employee_client, db, admin_user, employee_user, zonaprop):
    _account(db)
    item = _property(db, employee_user)
    existing = Client(first_name="Juan", last_name="Pérez", phone="11 5555-1234", owner_id=employee_user.id)
    db.add(existing)
    db.commit()
    zonaprop.message_rows = [
        _message(1, email="lucia@example.com", codigoAviso=f"crm-{item.id}", idContactoAccion=3),
        _message(2, nombre="Juan P", telefono="+54 9 11 5555 1234", codigoAviso=f"crm-{item.id}"),
        _message(3, nombre="", email="otro@example.com", codigoAviso="AVISO-EXTERNO", textoMensaje=None),
    ]

    assert client.post("/api/portals/zonaprop/leads/sync").json() == {"imported": 3}
    assert client.post("/api/portals/zonaprop/leads/sync", params={"force": True}).json() == {"imported": 0}

    lucia = db.scalars(select(Client).where(Client.email == "lucia@example.com")).one()
    assert (lucia.first_name, lucia.last_name, lucia.source, lucia.owner_id) == ("Lucía", "Gómez", "zonaprop", employee_user.id)
    assert lucia.client_type == "comprador" and lucia.status == "prospecto"
    assert db.scalars(select(Client).where(Client.phone == "11 5555-1234")).one().id == existing.id
    interests = db.scalars(select(Interest).where(Interest.property_id == item.id)).all()
    assert {interest.client_id for interest in interests} == {lucia.id, existing.id}

    activity = db.scalars(select(Activity).where(Activity.kind == "consulta_portal", Activity.client_id == lucia.id)).one()
    assert activity.description == "Pidió agendar una visita desde Zonaprop por Gorriti 4500: “Hola, ¿sigue disponible?”"
    assert activity.occurred_at.replace(tzinfo=None) == datetime(2026, 12, 1, 13, 30)

    # Sin propiedad del CRM: cliente sin dueño (lo ve un admin).
    unknown = db.scalars(select(Client).where(Client.email == "otro@example.com")).one()
    assert unknown.owner_id is None and unknown.first_name == "Consulta"

    employee_leads = employee_client.get("/api/portals/leads").json()
    assert {lead["name"] for lead in employee_leads} == {"Lucía Gómez", "Juan P"}
    assert employee_leads[0]["property"] == {"id": item.id, "name": "Gorriti 4500"}
    assert len(client.get("/api/portals/leads").json()) == 3


def test_sync_leads_waits_between_calls_and_survives_errors(client, db, zonaprop):
    account = _account(db)
    zonaprop.message_rows = [_message(1, email="a@example.com")]
    assert client.post("/api/portals/zonaprop/leads/sync").json() == {"imported": 1}
    assert client.post("/api/portals/zonaprop/leads/sync").json() == {"imported": 0}
    assert zonaprop.message_calls == 1

    account.leads_checked_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db.commit()
    zonaprop.fail_messages = True
    assert client.post("/api/portals/zonaprop/leads/sync").json() == {"imported": 0}
    db.expire_all()
    assert "No se pudo conectar" in db.scalars(select(PortalAccount)).one().last_error


def test_sync_leads_cursor_only_advances_after_a_complete_sync(client, db, zonaprop):
    account = _account(db)
    first_window = (datetime.now(timezone.utc) - timedelta(days=31)).date()
    zonaprop.fail_messages = True
    assert client.post("/api/portals/zonaprop/leads/sync").json() == {"imported": 0}
    zonaprop.fail_messages = False
    db.expire_all()
    assert db.get(PortalAccount, account.id).leads_synced_at is None

    # El reintento vuelve a pedir la ventana inicial completa.
    assert client.post("/api/portals/zonaprop/leads/sync?force=true").json() == {"imported": 0}
    assert zonaprop.since_seen == [first_window, first_window]
    db.expire_all()
    assert db.get(PortalAccount, account.id).leads_synced_at is not None


def test_sync_leads_resumes_a_batch_cut_by_the_page_limit(client, db, zonaprop, monkeypatch):
    account = _account(db)
    monkeypatch.setattr(zp_service, "LEADS_MAX_PAGES", 1)
    zonaprop.message_rows = [_message(n, email=f"cliente{n}@example.com") for n in range(1, 151)]
    assert client.post("/api/portals/zonaprop/leads/sync").json() == {"imported": 100}
    db.expire_all()
    saved = db.get(PortalAccount, account.id)
    assert saved.leads_next_page == 1 and saved.leads_synced_at is None

    # Sigue enseguida (sin esperar) desde la página donde quedó y con la misma fecha.
    assert client.post("/api/portals/zonaprop/leads/sync").json() == {"imported": 50}
    assert zonaprop.since_seen[0] == zonaprop.since_seen[1]
    db.expire_all()
    saved = db.get(PortalAccount, account.id)
    assert saved.leads_next_page == 0 and saved.leads_synced_at is not None
    assert len(db.scalars(select(PortalLead)).all()) == 150


def test_sync_leads_is_noop_without_setup(client, db):
    assert client.post("/api/portals/zonaprop/leads/sync").json() == {"imported": 0}


def test_callback_requires_secret_and_imports_once(anon_client, db, admin_user, zonaprop):
    item = _property(db, admin_user)
    body = {
        "idEvento": "ev-1", "tipoEvento": "CONTACTO_MENSAJE", "idMensaje": 77, "idTipoContacto": "2",
        "referencia": f"crm-{item.id}", "fechaRegistro": "2026-12-01T09:00:00.000-0300",
        "nombre": "Ana Ruiz", "email": "ana@example.com", "telefono": "+5491144440000", "mensaje": "Quiero visitarlo",
        "planDePublicacion": "SIMPLE",
    }
    url = "/api/portal-hooks/zonaprop/callback"
    assert anon_client.post(url, json=body).status_code == 401
    assert anon_client.post(url, json=body, headers={"Authorization": "otro"}).status_code == 401
    assert anon_client.post(url, json=body, headers={"Authorization": SECRET}).json() == {"ok": True}
    assert anon_client.post(url, json=body, headers={"Authorization": SECRET}).status_code == 200
    assert anon_client.post(url, json={"tipoEvento": "CREDITO"}, headers={"Authorization": SECRET}).status_code == 200

    lead = db.scalars(select(PortalLead)).one()
    assert (lead.external_id, lead.property_id, lead.contact_type) == ("77", item.id, 2)
    assert lead.payload["planDePublicacion"] == "SIMPLE"
    activity = db.scalars(select(Activity).where(Activity.kind == "consulta_portal")).one()
    assert activity.description.startswith("Pidió que lo llamen desde Zonaprop por Gorriti 4500")


def test_callback_disabled_without_secret(anon_client, zonaprop, monkeypatch):
    monkeypatch.setattr(settings, "zonaprop_callback_secret", None)
    response = anon_client.post("/api/portal-hooks/zonaprop/callback", json={}, headers={"Authorization": ""})
    assert response.status_code == 401


# ---------------------------------------------------------------------------------------------
# Campos nuevos de la propiedad
# ---------------------------------------------------------------------------------------------


def test_property_portal_fields_and_coordinates(client):
    base = {"address": "Thames 1200", "operation_type": "venta", "property_type": "casa"}
    assert client.post("/api/properties", json={**base, "latitude": -34.5}).status_code == 422
    created = client.post("/api/properties", json={
        **base, "rooms": 4, "covered_area_m2": 120, "garages": 2, "age_years": 0, "expenses": 45000,
        "latitude": -34.5, "longitude": -58.4,
    })
    assert created.status_code == 201
    data = created.json()
    assert (data["rooms"], data["garages"], data["age_years"], data["expenses"]) == (4, 2, 0, 45000)

    other = client.post("/api/properties", json=base).json()
    assert client.patch(f"/api/properties/{other['id']}", json={"latitude": -34.5}).status_code == 422
    assert client.patch(f"/api/properties/{data['id']}", json={"latitude": None, "longitude": None}).status_code == 200
    assert client.post("/api/properties", json={**base, "age_years": -1}).status_code == 422
