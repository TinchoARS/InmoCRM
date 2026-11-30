from io import BytesIO

import pytest
from PIL import Image

from app.core.config import settings
from app.models.property import Property


def _property_payload(**overrides):
    payload = {
        "address": "Rivadavia 1450",
        "city": "Buenos Aires",
        "operation_type": "venta",
        "property_type": "departamento",
        "status": "disponible",
        "price": 185000,
        "currency": "USD",
        "bedrooms": 2,
        "bathrooms": 1,
        "area_m2": 62,
        "description": "Luminoso y con amenities",
    }
    payload.update(overrides)
    return payload


def _image_bytes(fmt="JPEG", size=(2400, 1800), color=(30, 120, 200)) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", size, color).save(buffer, format=fmt)
    return buffer.getvalue()


def _upload(client, property_id, *images):
    files = [("files", (name, BytesIO(data), mime)) for name, data, mime in images]
    return client.post(f"/api/properties/{property_id}/images", files=files)


@pytest.fixture()
def property_id(client):
    response = client.post("/api/properties", json=_property_payload())
    assert response.status_code == 201
    return response.json()["id"]


# --- Propiedades ------------------------------------------------------------


def test_create_list_and_filter_properties(client, property_id):
    data = client.get("/api/properties?q=rivadavia&status=disponible&operation_type=venta").json()
    assert data["total"] == 1
    item = data["items"][0]
    assert item["address"] == "Rivadavia 1450"
    assert item["cover"] is None
    assert item["image_count"] == 0
    assert "images" not in item


def test_invalid_values_are_rejected_and_not_stored(client, db):
    response = client.post(
        "/api/properties", json=_property_payload(operation_type="permuta", property_type="castillo")
    )
    assert response.status_code == 422
    assert db.query(Property).count() == 0
    # El listado sigue funcionando (antes un registro inválido lo rompía con 500).
    assert client.get("/api/properties").status_code == 200

    assert client.get("/api/properties?status=inexistente").status_code == 422


def test_partial_update_and_required_fields(client, property_id):
    response = client.patch(f"/api/properties/{property_id}", json={"status": "reservada", "price": 180000})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "reservada"
    assert body["address"] == "Rivadavia 1450"

    assert client.patch(f"/api/properties/{property_id}", json={"address": None}).status_code == 422
    assert client.patch(f"/api/properties/{property_id}", json={"currency": "EUR"}).status_code == 422
    assert client.patch(f"/api/properties/{property_id}", json={"price": None}).status_code == 200


def test_only_admin_deletes_properties(client, employee_client, property_id):
    assert employee_client.delete(f"/api/properties/{property_id}").status_code == 403
    assert client.delete(f"/api/properties/{property_id}").status_code == 204
    assert client.get(f"/api/properties/{property_id}").status_code == 404


# --- Galería ----------------------------------------------------------------


def test_upload_generates_original_and_variants(client, property_id, storage):
    original = _image_bytes(size=(4000, 3000))
    response = _upload(client, property_id, ("frente.jpg", original, "image/jpeg"), ("cocina.png", _image_bytes("PNG"), "image/png"))
    assert response.status_code == 201, response.text
    images = response.json()
    assert [image["position"] for image in images] == [0, 1]

    first = images[0]
    assert (first["width"], first["height"]) == (4000, 3000)
    assert first["content_type"] == "image/jpeg"
    assert first["urls"]["original"].startswith("/media/properties/")

    def stored(url):
        return storage.root / url.removeprefix(settings.media_base_url + "/")

    # El original se guarda sin recomprimir; las variantes son WebP achicados.
    assert stored(first["urls"]["original"]).read_bytes() == original
    with Image.open(stored(first["urls"]["large"])) as large:
        assert large.format == "WEBP" and max(large.size) == 1600
    with Image.open(stored(first["urls"]["thumb"])) as thumb:
        assert thumb.format == "WEBP" and max(thumb.size) == 480

    detail = client.get(f"/api/properties/{property_id}").json()
    assert detail["cover"]["id"] == first["id"]
    assert detail["image_count"] == 2


def test_format_is_detected_by_content(client, property_id):
    # Un JPEG con nombre y tipo de HEIC (lo que a veces manda iOS) se acepta.
    response = _upload(client, property_id, ("IMG_0001.heic", _image_bytes(), "image/heic"))
    assert response.status_code == 201
    assert response.json()[0]["content_type"] == "image/jpeg"

    # Un archivo de texto con nombre de imagen se rechaza.
    response = _upload(client, property_id, ("foto.jpg", b"no soy una imagen", "image/jpeg"))
    assert response.status_code == 400
    assert "foto.jpg" in response.json()["detail"]


def test_heic_is_converted_to_jpeg(client, property_id):
    from pillow_heif import register_heif_opener

    register_heif_opener()
    buffer = BytesIO()
    Image.new("RGB", (800, 600), (200, 50, 50)).save(buffer, format="HEIF")

    response = _upload(client, property_id, ("IMG_0002.HEIC", buffer.getvalue(), "image/heic"))
    assert response.status_code == 201, response.text
    assert response.json()[0]["content_type"] == "image/jpeg"


def test_failed_batch_stores_nothing(client, property_id, storage):
    response = _upload(
        client,
        property_id,
        ("buena.jpg", _image_bytes(), "image/jpeg"),
        ("mala.jpg", b"basura", "image/jpeg"),
    )
    assert response.status_code == 400
    assert client.get(f"/api/properties/{property_id}").json()["image_count"] == 0
    assert not storage.root.exists() or not any(path.is_file() for path in storage.root.rglob("*"))


def test_upload_limits(client, property_id, monkeypatch):
    monkeypatch.setattr(settings, "max_image_mb", 1)
    big = _image_bytes("PNG", size=(3000, 3000))
    big += b"\0" * (2 * 1024 * 1024)  # garantiza > 1 MB
    assert _upload(client, property_id, ("grande.png", big, "image/png")).status_code == 413

    monkeypatch.setattr(settings, "max_images_per_upload", 2)
    small = ("a.jpg", _image_bytes(size=(50, 50)), "image/jpeg")
    assert _upload(client, property_id, small, small, small).status_code == 400

    monkeypatch.setattr(settings, "max_images_per_upload", 20)
    monkeypatch.setattr(settings, "max_images_per_property", 2)
    assert _upload(client, property_id, small, small).status_code == 201
    assert _upload(client, property_id, small).status_code == 400


def test_reorder_cover_and_delete_images(client, employee_client, property_id, storage):
    small = lambda name: (name, _image_bytes(size=(100, 80)), "image/jpeg")  # noqa: E731
    ids = [image["id"] for image in _upload(client, property_id, small("a.jpg"), small("b.jpg"), small("c.jpg")).json()]

    reordered = client.put(f"/api/properties/{property_id}/images/order", json={"image_ids": ids[::-1]})
    assert reordered.status_code == 200
    assert [image["id"] for image in reordered.json()] == ids[::-1]

    incomplete = client.put(f"/api/properties/{property_id}/images/order", json={"image_ids": ids[:2]})
    assert incomplete.status_code == 400

    # La galería la edita quien cargó la propiedad (acá, el admin) o un admin.
    assert employee_client.post(f"/api/properties/{property_id}/images/{ids[1]}/cover").status_code == 403
    cover = client.post(f"/api/properties/{property_id}/images/{ids[1]}/cover")
    assert cover.status_code == 200
    assert cover.json()[0]["id"] == ids[1]
    assert client.get(f"/api/properties/{property_id}").json()["cover"]["id"] == ids[1]

    assert employee_client.delete(f"/api/properties/{property_id}/images/{ids[1]}").status_code == 403
    assert client.delete(f"/api/properties/{property_id}/images/{ids[1]}").status_code == 204
    remaining = client.get(f"/api/properties/{property_id}").json()["images"]
    assert [image["position"] for image in remaining] == [0, 1]
    assert ids[1] not in [image["id"] for image in remaining]

    # Al borrar la propiedad se borran todos sus archivos.
    assert client.delete(f"/api/properties/{property_id}").status_code == 204
    assert not any(path.is_file() for path in storage.root.rglob("*"))


def test_images_of_other_property_are_not_accessible(client, property_id):
    other = client.post("/api/properties", json=_property_payload(address="Otra 123")).json()["id"]
    image_id = _upload(client, property_id, ("a.jpg", _image_bytes(size=(60, 60)), "image/jpeg")).json()[0]["id"]

    assert client.delete(f"/api/properties/{other}/images/{image_id}").status_code == 404
    assert client.post(f"/api/properties/{other}/images/{image_id}/cover").status_code == 404
