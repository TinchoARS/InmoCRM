# CRM Inmobiliario

CRM operativo para Zorba Bienes Raíces.

## Stack

- Frontend: Next.js + TypeScript + Tailwind + shadcn/ui
- Backend: FastAPI + SQLAlchemy 2 + Alembic
- Base de datos: PostgreSQL
- Auth: Auth.js
- Contenedores: Docker Compose

## Estado del proyecto

| Semana | Objetivo | Estado |
| ------ | -------- | ------ |
| 1 | Infraestructura, autenticación y dashboard básico | Listo |
| 2 | CRUD de clientes con búsqueda y filtros | Listo |
| 3 | CRUD de propiedades y carga de imágenes | Pendiente |

## Estructura

- `frontend/`: app Next.js con Auth.js, dashboard y módulo de clientes
- `backend/`: API FastAPI con SQLAlchemy 2 y Alembic
- `docker-compose.yml`: PostgreSQL + frontend + backend

## Variables

Copiar `.env.example` a `.env` y ajustar secretos.

## Primer arranque

1. Instalar dependencias del frontend.
2. Crear entorno virtual e instalar dependencias del backend.
3. Levantar PostgreSQL con Docker.
4. Ejecutar migraciones: `alembic upgrade head`
5. Correr frontend y backend.

## Semana 2 - Clientes

Endpoints disponibles en `/api/clients`:

- `GET /api/clients` con filtros `q`, `status`, `client_type`, `source`, `page`
- `POST /api/clients`
- `GET /api/clients/{id}`
- `PATCH /api/clients/{id}`
- `DELETE /api/clients/{id}`

Panel frontend en `/dashboard/clientes`.

## Tests backend

```bash
cd backend
pytest
```
