# CRM Inmobiliario

Semana 1 del proyecto:

- Infraestructura base
- Autenticacion
- Dashboard basico
- Docker
- PostgreSQL
- FastAPI
- Next.js + TypeScript
- Tailwind + shadcn/ui

## Estado actual

La base del monorepo ya esta preparada. Falta instalar dependencias y levantar los servicios.

## Estructura

- `frontend/`: app Next.js con Auth.js y dashboard
- `backend/`: API FastAPI con SQLAlchemy 2 y Alembic
- `docker-compose.yml`: PostgreSQL + frontend + backend

## Variables

Copiar `.env.example` a `.env` y ajustar secretos.

## Primer arranque

1. Instalar dependencias del frontend.
2. Crear entorno virtual e instalar dependencias del backend.
3. Levantar PostgreSQL con Docker.
4. Ejecutar migraciones.
5. Correr frontend y backend.

## Nota

No se configuraron aun los CRUD de clientes y propiedades. Eso entra en la semana 2 y 3.
