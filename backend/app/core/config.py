from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Zorba CRM API"
    database_url: str = "postgresql+psycopg://crm:crm_password@localhost:5432/crm_inmobiliaria"
    # Obligatoria: sin una clave propia cualquiera podría firmar tokens válidos.
    secret_key: str = ""
    algorithm: str = "HS256"
    # Debe coincidir con la duración de la sesión de Auth.js en el frontend (12 h).
    access_token_expire_minutes: int = 720
    cors_origins: list[str] = ["http://localhost:3000"]

    # Solo se usan para crear el primer administrador: `python -m app.cli create-admin`.
    admin_email: str = "admin@zorba.com"
    admin_password: str = "admin123"
    admin_name: str = "Administrador"

    # Imágenes de propiedades.
    storage_backend: Literal["local", "s3"] = "local"
    uploads_dir: Path = BACKEND_DIR / "uploads"
    # Base pública de las imágenes. Local: "/media", que Next reescribe a backend/uploads
    # (mismo origen, funciona también desde el celular en la red local). R2: dominio del bucket.
    media_base_url: str = "/media"
    # Cloudflare R2 (API compatible con S3). Solo con storage_backend="s3".
    s3_endpoint_url: str | None = None
    s3_bucket: str | None = None
    s3_access_key_id: str | None = None
    s3_secret_access_key: str | None = None
    s3_region: str = "auto"

    max_image_mb: int = 25
    max_images_per_property: int = 60
    max_images_per_upload: int = 20
    # Tope de un request completo. Cloudflare corta en 100 MB; el frontend arma tandas por debajo.
    max_request_mb: int = 95

    @field_validator("secret_key")
    @classmethod
    def _require_real_secret(cls, value: str) -> str:
        if len(value) < 32 or value.lower() in {"change-me", "cambiar", "changeme"}:
            raise ValueError("Definí SECRET_KEY con al menos 32 caracteres (openssl rand -hex 32)")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
