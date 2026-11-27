"""Almacenamiento de archivos intercambiable.

- `local`: disco en `settings.uploads_dir` (solo desarrollo). El backend lo sirve en `/uploads`.
- `s3`: cualquier servicio compatible con S3; en producción, Cloudflare R2.

El resto del código solo conoce claves (`properties/12/ab34.../large.webp`) y pide la URL pública
con `url(key)`, así que cambiar de backend es cambiar variables de entorno.
"""

from functools import lru_cache
from pathlib import Path
from typing import Protocol

from app.core.config import settings

# Las claves llevan un UUID, el contenido nunca cambia: se puede cachear para siempre.
CACHE_CONTROL = "public, max-age=31536000, immutable"


class Storage(Protocol):
    def save(self, key: str, data: bytes, content_type: str) -> None: ...

    def delete(self, key: str) -> None: ...

    def url(self, key: str) -> str: ...


def _public_url(key: str) -> str:
    return f"{settings.media_base_url.rstrip('/')}/{key}"


class LocalStorage:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError(f"Clave fuera del directorio de uploads: {key}")
        return path

    def save(self, key: str, data: bytes, content_type: str) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def delete(self, key: str) -> None:
        path = self._path(key)
        path.unlink(missing_ok=True)
        # Limpia carpetas vacías hasta la raíz de uploads.
        parent = path.parent
        while parent != self.root and parent.is_relative_to(self.root):
            try:
                parent.rmdir()
            except OSError:
                break
            parent = parent.parent

    def url(self, key: str) -> str:
        return _public_url(key)


class S3Storage:
    def __init__(self) -> None:
        import boto3  # import diferido: en desarrollo local no hace falta

        missing = [
            name
            for name in ("s3_endpoint_url", "s3_bucket", "s3_access_key_id", "s3_secret_access_key")
            if not getattr(settings, name)
        ]
        if missing:
            raise RuntimeError(f"Faltan variables para STORAGE_BACKEND=s3: {', '.join(missing)}")

        self.bucket = settings.s3_bucket
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.s3_access_key_id,
            aws_secret_access_key=settings.s3_secret_access_key,
            region_name=settings.s3_region,
        )

    def save(self, key: str, data: bytes, content_type: str) -> None:
        self.client.put_object(
            Bucket=self.bucket, Key=key, Body=data, ContentType=content_type, CacheControl=CACHE_CONTROL
        )

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=key)

    def url(self, key: str) -> str:
        return _public_url(key)


@lru_cache
def _build_storage() -> Storage:
    if settings.storage_backend == "s3":
        return S3Storage()
    return LocalStorage(settings.uploads_dir)


def get_storage() -> Storage:
    """Dependencia de FastAPI; en tests se reemplaza por un LocalStorage temporal."""
    return _build_storage()
