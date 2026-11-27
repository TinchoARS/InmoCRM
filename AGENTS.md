# InmoCRM — CRM inmobiliario de Zorba Bienes Raíces

Contexto compartido para todos los agentes (Claude Code, Codex, OpenCode, Vibe, Gemini).
Las reglas de orquestación y la hoja de ruta están en `CLAUDE.md`.

## Producto

CRM de **uso interno** para gestionar propiedades y clientes de forma eficiente.

- **Mobile-first.** Se usa mucho desde el celular en la calle (visitas, fotos, consultas rápidas).
  Toda pantalla nueva se diseña y prueba primero en 375 px de ancho y después en escritorio.
- **Imágenes en alta calidad.** Galería de fotos por propiedad: se guarda el original y se
  generan variantes livianas (mediana y miniatura) para que el celular cargue rápido.
  Las imágenes **nunca** se guardan de forma permanente en el servidor de la app:
  en producción van a almacenamiento de objetos (Cloudflare R2, compatible con S3);
  en local, a `backend/uploads/` a través de la misma interfaz de almacenamiento.
- **Multiusuario.** Roles `admin` y `empleado`. El admin gestiona usuarios.
- **Agenda conectada a Google Calendar** para organizar visitas (semana 5).
- **Futuro:** bot de AI con autonomía sobre el CRM. Por eso la API tiene que estar bien
  tipada, documentada (OpenAPI) y registrar historial de actividades.

## Stack

| Capa | Tecnología |
|---|---|
| Frontend | Next.js 15 (App Router) + React 19 + TypeScript + Tailwind + componentes estilo shadcn/ui |
| Auth | Auth.js (next-auth v5), sesión JWT; el backend emite y valida su propio token |
| Backend | FastAPI + SQLAlchemy 2 + Alembic + Pydantic v2 (Python 3.11) |
| Base de datos | PostgreSQL 18 (local y producción). SQLite en memoria solo para tests |
| Imágenes | Interfaz de storage: `local` (dev) / `s3` (Cloudflare R2 en producción) |
| Hosting | A definir (probablemente Cloudflare). No desplegar nada sin autorización |

## Estructura

- `backend/app/api/routes/` — endpoints. `backend/app/models/` — modelos SQLAlchemy.
  `backend/app/schemas/` — esquemas Pydantic. `backend/alembic/versions/` — migraciones.
  `backend/tests/` — pytest.
- `frontend/app/` — rutas (App Router). `frontend/components/` — UI por módulo.
  `frontend/lib/*-api.ts` — clientes de la API. `frontend/types/` — tipos compartidos.

## Levantar en local (Windows, sin Docker)

```bash
# Postgres portable (instalado en D:\Tools, datos en D:\Tools\pgdata)
D:/Tools/postgresql-18/bin/pg_ctl -D D:/Tools/pgdata -l D:/Tools/pgdata/server.log start

# Backend  (http://localhost:8000, docs en /docs)
cd backend
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000

# Frontend (http://localhost:3000)
cd frontend
npm run dev
```

Variables: `backend/.env` y `frontend/.env.local` (no se suben a git; ver `.env.example`).

## Verificación obligatoria antes de dar algo por terminado

- Backend: `cd backend && .venv/Scripts/python -m pytest -q` en verde.
- Frontend: `cd frontend && npx tsc --noEmit` sin errores y `npm run build` sin errores.
- Probar el flujo en el navegador en ancho mobile (375 px) y escritorio.

## Convenciones

- Idioma: interfaz, mensajes de error al usuario y documentación en **español**;
  código (nombres de variables, funciones, tablas) en **inglés**.
- Backend: todo endpoint nuevo exige usuario autenticado (`Depends(get_current_user)`) salvo
  `/health` y `/api/auth/login`. Validar entradas con esquemas Pydantic, también las que llegan
  por `Form(...)`. Cada cambio de modelo lleva su migración Alembic. Cada endpoint, su test.
- Frontend: el navegador **no** llama al backend directo; usa el proxy `/api/backend/*` de Next,
  que agrega el token de la sesión. Componentes chicos por módulo en `components/<módulo>/`.
  Tap targets de al menos 44 px, formularios usables con una mano, sin scroll horizontal.
- Imágenes en el frontend: mostrar siempre la variante adecuada (miniatura en listas, mediana en
  detalle, original solo al ampliar), con `loading="lazy"`.

## Límites para agentes externos

- No hacer `git commit`, `git push` ni cambiar de rama: eso lo decide el usuario.
- No instalar dependencias nuevas sin que la tarea lo indique explícitamente.
- No leer ni copiar `.env`, `.env.local` ni secretos.
- Tocar solo los archivos del alcance de la tarea; si hace falta cambiar un contrato de la API,
  detenerse y reportarlo en vez de modificar el backend.
