import mimetypes

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.core.config import settings
from app.core.request_limits import RequestLimitsMiddleware

app = FastAPI(title="Zorba CRM API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Va después de CORS en el código = se ejecuta antes que el resto (más afuera).
app.add_middleware(RequestLimitsMiddleware, max_body_bytes=settings.max_request_mb * 1024 * 1024)

app.include_router(api_router, prefix="/api")

# En desarrollo las imágenes se sirven desde el disco. En producción (R2) las sirve el bucket.
if settings.storage_backend == "local":
    # Windows no siempre registra .webp y StaticFiles lo serviría como text/plain.
    mimetypes.add_type("image/webp", ".webp")
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=settings.uploads_dir), name="uploads")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
