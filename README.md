# InmoCRM

CRM inmobiliario de uso interno para Zorba Bienes Raíces: propiedades, clientes, galería de fotos
en alta calidad y, más adelante, agenda con Google Calendar y un bot de AI. Pensado primero para
el celular.

Contexto para agentes y convenciones: [`AGENTS.md`](AGENTS.md). Orquestación y hoja de ruta:
[`CLAUDE.md`](CLAUDE.md). Plan de cada semana: [`docs/semanas/`](docs/semanas/).

## Stack

| Capa | Tecnología |
|---|---|
| Frontend | Next.js 15 (App Router) + React 19 + TypeScript + Tailwind |
| Auth | Auth.js (next-auth v5) con sesión JWT; el backend emite y valida su propio token |
| Backend | FastAPI + SQLAlchemy 2 + Alembic + Pydantic v2 (Python 3.11) |
| Base de datos | PostgreSQL 18 (SQLite en memoria para los tests) |
| Imágenes | Disco local en desarrollo; Cloudflare R2 (compatible con S3) en producción |

## Estado

| Semana | Contenido | Estado |
|---|---|---|
| 1 | Infraestructura, login y dashboard básico | Hecha |
| 2 | Clientes: CRUD, búsqueda, filtros y paginación | Hecha |
| 3 | Propiedades con galería de fotos, storage intercambiable, usuarios y roles, tests | En revisión |
| 4 | Relación cliente-propiedad e historial de actividades | Pendiente |
| 5 | Agenda de visitas con Google Calendar | Pendiente |
| 6 | Pulido mobile y UX, permisos finos, tests de punta a punta | Pendiente |

## Levantar en local (Windows, sin Docker)

Requisitos: Python 3.11, Node 20+ y PostgreSQL 18. En esta PC se usa la versión portable
(binarios en `D:\Tools\postgresql-18`, datos en `D:\Tools\pgdata`).

```bash
# 1. Base de datos
D:/Tools/postgresql-18/bin/pg_ctl -D D:/Tools/pgdata -l D:/Tools/pgdata/server.log start

# 2. Backend (http://localhost:8000, documentación interactiva en /docs)
cd backend
py -3.11 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
cp .env.example .env                       # completar SECRET_KEY (obligatoria, 32+ caracteres:
                                           # openssl rand -hex 32) y ADMIN_PASSWORD
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m app.cli create-admin   # crea el primer admin (idempotente)
.venv/Scripts/python -m app.cli seed-demo     # opcional: propiedades de ejemplo
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000

# 3. Frontend (http://localhost:3000)
cd frontend
npm ci
cp .env.example .env.local                 # completar AUTH_SECRET
npm run dev
```

Para probar desde el celular en la misma red, abrir `http://<IP-de-la-PC>:3000`
(las fotos se sirven por el mismo origen gracias a la reescritura `/media`).

## Arquitectura en dos líneas

- El navegador **nunca** habla con el backend: llama a `/api/backend/*`, un route handler de Next
  que agrega el token de la sesión (guardado en la cookie cifrada de Auth.js) y reenvía a
  `API_URL/api/*`.
- Las fotos se guardan a través de una interfaz de storage: `STORAGE_BACKEND=local` escribe en
  `backend/uploads/` (servido en `/media`), `STORAGE_BACKEND=s3` escribe en un bucket de R2.

## API

Todo requiere `Authorization: Bearer <token>` salvo `/health` y `POST /api/auth/login`.
Documentación completa en `http://localhost:8000/docs`.

| Endpoint | Rol | Notas |
|---|---|---|
| `POST /api/auth/login` | — | Devuelve `access_token` (12 h) y el usuario |
| `GET /api/auth/me` | todos | |
| `GET /api/dashboard` | todos | Resumen y agenda personal del usuario (la agenda se llena en la semana 5) |
| `GET/POST /api/users`, `PATCH /api/users/{id}` | admin | El admin no puede desactivarse ni quitarse el rol. Cambiar la contraseña cierra las sesiones abiertas de ese usuario. Se puede cambiar el email (409 si ya existe) |
| `GET/POST /api/clients`, `GET/PATCH /api/clients/{id}` | todos | Filtros `q`, `status`, `client_type`, `source`, `page` |
| `DELETE /api/clients/{id}` | admin | |
| `GET/POST /api/properties`, `GET/PATCH /api/properties/{id}` | todos | JSON. Filtros `q`, `operation_type`, `status`, `property_type`, `bedrooms_min`, `bathrooms_min`, `area_min`, `area_max`, `created_by`, `page`. El estado tiene que corresponder a la operación. Cada propiedad informa quién la cargó (`created_by`) |
| `DELETE /api/properties/{id}` | admin | Borra también sus fotos |
| `POST /api/properties/{id}/images` | todos | Multipart, campo `files` (hasta 20 por vez, 25 MB c/u, 60 por propiedad). Máximo 95 MB por envío; el frontend arma tandas de hasta 90 MB |
| `PUT /api/properties/{id}/images/order` | todos | `{ "image_ids": [...] }` con todos los ids; el primero es la portada |
| `POST /api/properties/{id}/images/{image_id}/cover` | todos | |
| `DELETE /api/properties/{id}/images/{image_id}` | todos | |

### Estados según la operación

| Operación | Estados posibles |
|---|---|
| Venta | disponible, reservada, vendida, pausada |
| Alquiler y temporario | disponible, reservada, alquilada, pausada |

### Sesiones

El frontend vuelve a leer el usuario del backend cada 60 segundos, así un cambio de rol, una desactivación o un cambio de contraseña se aplican en menos de un minuto; el backend además verifica el usuario en cada request.

### Fotos

Se guarda el original tal como se subió (las HEIC/AVIF del iPhone se convierten a JPEG de alta
calidad) y se generan dos variantes WebP sin metadatos: `large` (1600 px, para el detalle) y
`thumb` (480 px, para listas). Cada foto expone `urls.original`, `urls.large` y `urls.thumb`.

## Tests y verificación

```bash
cd backend && .venv/Scripts/python -m pytest -q
cd frontend && npx tsc --noEmit && npm run build
```

## Despliegue

Todavía no hay despliegue: todo corre en local. `docker-compose.yml` y `backend/Dockerfile` quedan
como referencia (falta el `Dockerfile` del frontend). El hosting probable es Cloudflare, con las
fotos en R2 y una base Postgres administrada. Cloudflare corta los requests de más de 100 MB y por eso las subidas de fotos van en tandas.
