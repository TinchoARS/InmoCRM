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

    # Google Calendar: cada usuario conecta su propio calendario (OAuth 2.0, servidor).
    # Sin GOOGLE_CLIENT_ID/SECRET la integración queda desactivada y la agenda funciona igual.
    google_client_id: str | None = None
    google_client_secret: str | None = None
    # Página del frontend a la que Google vuelve tras el consentimiento (se registra en Google Cloud).
    google_redirect_uri: str = "http://localhost:3000/dashboard/agenda/google"
    # calendar.events.owned: solo eventos de calendarios propios del usuario (el más acotado).
    google_scopes: str = "openid email https://www.googleapis.com/auth/calendar.events.owned"
    # Clave para cifrar los refresh tokens en la base. Si falta, se deriva de SECRET_KEY
    # (cambiar SECRET_KEY obliga a reconectar los calendarios).
    google_token_key: str | None = None
    # Para el link "Ver en el CRM" dentro de cada evento.
    frontend_url: str = "http://localhost:3000"

    # Zonaprop (API "Open" de Grupo QuintoAndar / Navent). Sin credenciales la integración queda
    # apagada. Las credenciales de integrador se piden a integracion@ar.quintoandar.com.
    zonaprop_client_id: str | None = None
    zonaprop_client_secret: str | None = None
    zonaprop_environment: Literal["sandbox", "production"] = "sandbox"
    # Código de integrador que da soporte de Zonaprop: arma el botón "Login" que asocia la inmobiliaria.
    zonaprop_integrator: str | None = None
    # Valor del encabezado Authorization que Zonaprop manda en cada callback (secreto compartido).
    zonaprop_callback_secret: str | None = None
    zonaprop_user_agent: str = "InmoCRM/1.0"
    # Base pública (https) desde donde los portales descargan las fotos cuando MEDIA_BASE_URL es
    # relativa. Vacío: FRONTEND_URL. Con R2, MEDIA_BASE_URL ya es pública y esto no se usa.
    public_media_base_url: str | None = None

    # Asistente de AI. Sin proveedor configurado queda apagado y el resto del CRM funciona igual.
    # "anthropic": API de Claude (SDK oficial). "openai": cualquier API compatible con OpenAI
    # Chat Completions (OpenAI, Gemini, DeepSeek, Mistral, OpenRouter, Ollama) vía ASSISTANT_BASE_URL.
    assistant_provider: Literal["", "anthropic", "openai"] = ""
    # Vacío: claude-opus-5-5 con "anthropic". Con "openai" es obligatorio.
    assistant_model: str | None = None
    assistant_api_key: str | None = None
    assistant_base_url: str | None = None
    # Esfuerzo de razonamiento (solo Claude): low | medium | high. Vacío = el del modelo.
    assistant_effort: str | None = "medium"
    assistant_max_tokens: int = 16000
    # Tope de llamadas al modelo por mensaje (consultas encadenadas) y de mensajes por usuario y día.
    assistant_max_steps: int = 8
    assistant_daily_limit: int = 150
    # Cuántos mensajes anteriores de la conversación se le mandan al modelo.
    assistant_history_messages: int = 20

    @property
    def google_enabled(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def zonaprop_enabled(self) -> bool:
        return bool(self.zonaprop_client_id and self.zonaprop_client_secret)

    @property
    def assistant_enabled(self) -> bool:
        if self.assistant_provider == "anthropic":
            return bool(self.assistant_api_key)
        if self.assistant_provider == "openai":
            return bool(self.assistant_base_url and self.assistant_model)
        return False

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
