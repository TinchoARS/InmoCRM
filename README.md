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
| 3 | Propiedades con galería de fotos, storage intercambiable, usuarios y roles, tests | Hecha |
| 4 | Relación cliente-propiedad, dueño de clientes y propietarios | Hecha |
| 5 | Agenda personal con Google Calendar | Hecha (falta probar con una cuenta real de Google) |
| 6 | Pulido mobile y UX, permisos finos, tests de punta a punta | Hecha |
| 7 | Asistente de AI dentro del CRM: consulta libre y cambios con confirmación | Hecha |
| 8 | Portales: publicar en Zonaprop y recibir sus consultas (Argenprop preparado) | Hecha (falta probar con credenciales de Zonaprop) |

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
.venv/Scripts/python -m app.cli seed-demo     # opcional: propiedades, clientes, intereses, visitas, propuestas y notas de ejemplo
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
| `GET/POST /api/clients`, `GET/PATCH /api/clients/{id}` | todos | Filtros `q`, `status`, `client_type`, `source`, `page`. Listado acepta `scope=mine|all` (all solo admin). PATCH acepta `owner_id` (solo admin) para reasignar el dueño; el nuevo dueño sale de los compartidos |
| `PUT /api/clients/{id}/shares` | dueño o admin | Comparte el cliente con compañeros (lista completa de `user_ids`) |
| `DELETE /api/clients/{id}` | dueño o admin | Borra también sus intereses, visitas y propuestas (el historial queda) |
| `GET/POST /api/properties`, `GET/PATCH /api/properties/{id}` | todos | JSON. Filtros `q`, `operation_type`, `status`, `property_type`, `bedrooms_min`, `bathrooms_min`, `area_min`, `area_max`, `created_by`, `page`. El estado tiene que corresponder a la operación. Cada propiedad informa quién la cargó (`created_by`). Solo quien la cargó o un admin la edita (`can_edit` en cada propiedad; 403 si no) |
| `DELETE /api/properties/{id}` | admin | Borra también sus fotos |
| `POST /api/properties/{id}/images` | quien la cargó o admin | Multipart, campo `files` (hasta 20 por vez, 25 MB c/u, 60 por propiedad). Máximo 95 MB por envío; el frontend arma tandas de hasta 90 MB |
| `PUT /api/properties/{id}/images/order` | quien la cargó o admin | `{ "image_ids": [...] }` con todos los ids; el primero es la portada |
| `POST /api/properties/{id}/images/{image_id}/cover` | quien la cargó o admin | |
| `DELETE /api/properties/{id}/images/{image_id}` | quien la cargó o admin | |
| `GET/POST /api/interests` (filtros `client_id`, `property_id`) | todos | PATCH/DELETE `/api/interests/{id}`. Un interés por cliente y propiedad (409 si se repite). Editar: cualquiera que vea el cliente. Borrar: quien lo cargó, el dueño del cliente o un admin (`can_delete`) |
| `GET/POST /api/visits` (filtros `client_id`, `property_id`, `assigned_to`, `status`, `date_from`, `date_to`, `order`) | todos | GET/PATCH `/api/visits/{id}`. DELETE solo admin. PATCH: responsable, quien la cargó, dueño del cliente o admin (`can_edit`) |
| `GET/POST /api/proposals` (filtros `client_id`, `property_id`, `status`) | todos | PATCH `/api/proposals/{id}`. DELETE solo admin. PATCH: quien la cargó, dueño del cliente o admin (`can_edit`) |
| `GET/POST /api/activities` (filtros `client_id`, `property_id`, `user_id`, `kind`, `date_from`, `date_to`) | todos | DELETE `/api/activities/{id}` (solo manuales, autor o admin). Registra automáticamente altas, cambios y bajas de clientes y propiedades. El historial de un cliente borrado solo lo ve un admin |
| `GET /api/users/options` | todos | Usuarios activos (id y nombre) para elegir responsable |
| `GET /api/assistant/status` | todos | Si el asistente está configurado, modelo y mensajes usados hoy |
| `GET /api/assistant/conversations`, `GET/DELETE /api/assistant/conversations/{id}` | dueño de la conversación | Cada usuario ve solo las suyas |
| `POST /api/assistant/messages` | todos | `{ content, conversation_id? }`. 503 sin configurar, 429 límite diario, 502 falla del proveedor. Los cambios vuelven como acciones `pending` |
| `POST /api/assistant/actions/{id}/confirm`, `.../reject` | dueño de la acción | Confirmar ejecuta con los permisos del usuario (`confirmed` o `failed` con el motivo). 409 si ya se resolvió |
| `GET /api/dashboard` | todos | Trae las próximas 5 visitas del usuario y `pending_proposals` |

### Estados según la operación

| Operación | Estados posibles |
|---|---|
| Venta | disponible, reservada, vendida, pausada |
| Alquiler y temporario | disponible, reservada, alquilada, pausada |

### Clientes: dueño, compartir y propietarios

- Cada cliente le pertenece a quien lo carga (`owner`). La lista muestra por defecto los míos y los compartidos conmigo; un empleado no ve clientes ajenos (la API responde 404).
- El admin también arranca con los suyos y puede pedir todos con `scope=all`.
- El dueño (o un admin) lo comparte con compañeros; ellos lo ven y lo editan, pero no lo comparten ni lo borran. Borrar: dueño o admin.
- Intereses, visitas, propuestas, historial y el dashboard respetan la misma visibilidad; una visita asignada a alguien la ve aunque el cliente no sea suyo.
- Tipos: comprador, inquilino, propietario. Orígenes: web, zonaprop, facebook, whatsapp, referido. Obligatorios: nombre y teléfono.
- Un propietario se vincula con propiedades existentes (`property_ids`, lista completa); cada propiedad tiene a lo sumo un propietario (`owner_client` en el detalle de la propiedad). Queda en el historial.

### Relación cliente-propiedad

- Interés: alto, medio o bajo, uno por cliente y propiedad. Agendar una visita o cargar una propuesta lo crea si no existe.
- Visitas: tienen un responsable (por defecto quien la agenda); es la agenda personal que en la semana 5 se sincroniza con su Google Calendar. Estados: programada, realizada, cancelada, no asistió.
- Choque de horarios: si el responsable ya tiene una visita programada superpuesta, la API responde 409 con `conflicts`; se puede agendar igual con `allow_overlap: true`.
- Propuestas: monto y moneda (USD/ARS); estados pendiente, contraoferta, aceptada, rechazada, retirada. Aceptar no cambia sola el estado de la propiedad.
- Historial: las acciones sobre intereses, visitas y propuestas generan actividades automáticas que no se borran; las manuales (nota, llamada, WhatsApp, email, reunión) las borra su autor o un admin. Si se borra un cliente o una propiedad, el historial se conserva.
- Fechas: la API recibe y devuelve fechas con zona horaria (UTC); el historial se redacta en hora de Argentina.

### Agenda y Google Calendar

Cada usuario puede conectar su propio Google Calendar desde la Agenda: sus visitas programadas se copian solas como eventos con aviso en el celular. Todo cambio en el CRM se copia a Google; de vuelta, si el usuario mueve un evento en Google Calendar (día, hora o duración), la visita se reprograma en el CRM al abrir la Agenda y queda en el historial. Si no se configuran credenciales, la agenda funciona igual.

**Cómo crear las credenciales (una sola vez):**

1. En [Google Cloud Console](https://console.cloud.google.com/) crear un proyecto y habilitar la API "Google Calendar API".
2. Configurar la pantalla de consentimiento (Google Auth Platform): tipo "External" (o "Internal" si la inmobiliaria usa Google Workspace), agregar los scopes `openid`, `email` y `https://www.googleapis.com/auth/calendar.events.owned`, y en modo de prueba cargar como "usuarios de prueba" los mails de Google de cada empleado.
3. Crear un "ID de cliente de OAuth" tipo "Aplicación web" con URI de redireccionamiento autorizado `http://localhost:3000/dashboard/agenda/google` (en producción, la URL real del frontend + `/dashboard/agenda/google`).
4. Copiar el ID y el secreto a `backend/.env` como `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` y `GOOGLE_REDIRECT_URI` (si no es localhost) y reiniciar el backend.

> ⚠️ **Aviso importante:** en modo de prueba Google corta la conexión a los 7 días (hay que tocar "Volver a conectar"). Para uso diario, publicar la app ("In production") o usar tipo "Internal".

| Método | Ruta | Qué hace |
|---|---|---|
| `GET` | `/api/google-calendar` | Estado de mi conexión |
| `POST` | `/api/google-calendar/connect` | URL de Google para dar permiso (503 si no está configurado) |
| `POST` | `/api/google-calendar/callback` | `{code, state}` → guarda la conexión y copia las próximas visitas |
| `PATCH` | `/api/google-calendar` | `{reminder_minutes}` (hasta 5, en minutos) y los aplica |
| `POST` | `/api/google-calendar/sync` | Reintenta copiar las próximas visitas |
| `POST` | `/api/google-calendar/pull` | Trae al CRM las visitas que se movieron en Google Calendar (`{updated}`; 0 sin conexión) |
| `DELETE` | `/api/google-calendar` | Desconecta: borra eventos futuros y revoca el permiso |

### Portales (Zonaprop)

Desde el detalle de una propiedad se publica, actualiza y despublica el aviso en Zonaprop; las consultas que llegan por el portal crean el cliente, lo marcan como interesado y quedan en el historial. Configuración (admin, menú "Portales"), requisitos para publicar y variables: [`docs/zonaprop.md`](docs/zonaprop.md). Sin `ZONAPROP_CLIENT_ID` y `ZONAPROP_CLIENT_SECRET` queda apagado.

| Método | Ruta | Qué hace |
|---|---|---|
| `GET` | `/api/portals/zonaprop` | Cuenta de la inmobiliaria en Zonaprop y si está autorizada |
| `PUT` | `/api/portals/zonaprop` | Datos de la cuenta (admin) |
| `POST` | `/api/portals/zonaprop/verify` | Pregunta a Zonaprop si la inmobiliaria autorizó al CRM (admin) |
| `GET` | `/api/portals/zonaprop/options` | Planes (con avisos disponibles) y tipos de propiedad |
| `GET` | `/api/portals/zonaprop/locations` | Árbol de ubicaciones (`?parent_id`) y `/locations/at?lat&lng` |
| `POST` | `/api/portals/zonaprop/leads/sync` | Trae las consultas nuevas (`{imported}`; como mucho cada 2 min salvo `?force=true`) |
| `GET` | `/api/portals/leads` | Últimas consultas de portales de los clientes que veo |
| `GET` | `/api/properties/{id}/portals` | Estado del aviso, lo que falta para publicar y sugerencias |
| `PUT` | `/api/properties/{id}/portals/zonaprop` | Publica o actualiza el aviso |
| `DELETE` | `/api/properties/{id}/portals/zonaprop` | Despublica |
| `POST` | `/api/properties/{id}/portals/zonaprop/refresh` | Consulta a Zonaprop cómo quedó el aviso |
| `POST` | `/api/portal-hooks/zonaprop/callback` | Público: consultas al instante, validado con `ZONAPROP_CALLBACK_SECRET` |

### Permisos

- Roles: admin y empleado.
- Propiedades y su galería las edita quien las cargó o un admin.
- Visitas, propuestas e intereses: quién puede editarlos o borrarlos está en la tabla de la API (`can_edit` / `can_delete`).
- Borrar propiedades, visitas y propuestas es solo admin.
- El admin ve la pantalla Actividad (`/dashboard/actividad`) con filtros por usuario, tipo y fechas, y puede cambiar el dueño de un cliente.

### Asistente de AI

Chat dentro del CRM (`/dashboard/asistente`): responde consultas al momento y propone los cambios para que el usuario los confirme. Se apaga si no hay proveedor configurado. Configuración, costos por proveedor y seguridad: [`docs/asistente.md`](docs/asistente.md).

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

Tests de punta a punta con Playwright (usa el Chrome instalado; no descarga navegadores). Levantan solos un backend en el puerto 8001 con una base aparte, `crm_e2e`, que se borra y se crea en cada corrida (necesita el Postgres local encendido; nunca toca la base de desarrollo), y un frontend en el 3001. Corren en escritorio (1280 px) y en celular (375 px, sin scroll horizontal) y guardan capturas en `frontend/e2e/screenshots/`.

```bash
cd frontend && npm run test:e2e
```

## Despliegue

Todavía no hay despliegue: todo corre en local. `docker-compose.yml` y `backend/Dockerfile` quedan
como referencia (falta el `Dockerfile` del frontend). El hosting probable es Cloudflare, con las
fotos en R2 y una base Postgres administrada. Cloudflare corta los requests de más de 100 MB y por eso las subidas de fotos van en tandas.
