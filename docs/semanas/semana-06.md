# Semana 6 — Pulido mobile y UX, permisos finos y tests de punta a punta

Objetivo: cerrar los huecos de permisos entre admin y empleado, darle al admin un registro de
quién hizo qué, integrar el rediseño visual claro, revisar todas las pantallas a 375 px y
sumar tests de punta a punta con Playwright.

Decisión del usuario (2026-11-30): se mantienen los dos roles (admin y empleado) y se ajustan
las reglas; no hay un rol nuevo ni permisos por usuario.

## Tareas

| # | Tarea | Peso | Prioridad | Agente | Modelo / effort | Estado |
|---|---|---|---|---|---|---|
| B1 | Permisos finos: edición de propiedades, visitas, propuestas e intereses según quién los cargó; reasignar dueño de un cliente (admin) | M | P0 | Claude Code | — | Hecha |
| B2 | Auditoría: nuevas actividades automáticas de clientes y propiedades, actividades solo para admin, filtros por fecha | M | P0 | Claude Code | — | Hecha |
| F1 | UI de permisos (`can_edit` / `can_delete`), pantalla de Actividad para el admin y reasignación de dueño | M | P0 | Codex | gpt-6.2-sol / low | Hecha |
| F2 | Integrar el rediseño visual claro (cambios del usuario) y pasar al tema nuevo lo que quedó oscuro | S | P1 | Claude Code + Codex | gpt-6-luna / low | Hecha |
| F3 | Revisión a 375 px de todas las pantallas (capturas con Playwright) y correcciones | M | P0 | Codex | gpt-6.1-terra (revisión) + gpt-6.2-sol / low | Hecha |
| T1 | Infraestructura e2e: Playwright con el Chrome instalado, base `crm_e2e`, backend 8001 y frontend 3001, datos semilla | M | P0 | Claude Code | — | Hecha |
| T2 | Specs e2e: login, clientes, propiedades, visitas, permisos del empleado y sin scroll horizontal a 375 px | M | P1 | Codex | gpt-6.2-sol / low | Hecha |
| D1 | Documentación: README, CLAUDE.md, este archivo | S | P2 | Vibe | — | Hecha |
| X1 | Verificación: pytest, tsc, build, e2e, navegador y review cruzado | M | P0 | Claude Code + Codex | gpt-6.2-sol / medium | Hecha |

## Reglas de permisos (B1)

| Acción | Admin | Empleado |
|---|---|---|
| Ver propiedades | Todas | Todas |
| Editar propiedad y su galería | Todas | Las que cargó |
| Borrar propiedad | Sí | No |
| Ver / editar cliente | Todos | Suyos y compartidos con él |
| Compartir / borrar cliente | Sí | Los suyos |
| Reasignar dueño de un cliente | Sí | No |
| Editar visita | Todas | Las que tiene asignadas, las que agendó o las de sus clientes |
| Borrar visita | Sí | No (se cancela) |
| Editar propuesta | Todas | Las que cargó o las de sus clientes |
| Borrar propuesta | Sí | No (se retira) |
| Editar interés | De los clientes que ve | De los clientes que ve |
| Borrar interés | Sí | Los que cargó o los de sus clientes |
| Ver historial | Todo, incluido el de clientes borrados | De sus clientes y de propiedades |

Las lecturas devuelven `can_edit` (propiedad, visita, propuesta) y `can_delete` (interés) para
que la interfaz muestre solo las acciones permitidas. La API valida igual: si no corresponde,
responde 403.

## Auditoría (B2)

- Actividades automáticas nuevas: `cliente_creado`, `cliente_reasignado`, `cliente_eliminado`,
  `propiedad_creada`, `propiedad_actualizada` (precio, estado, operación o dirección) y
  `propiedad_eliminada`.
- Columna `admin_only` en `activities`: al borrar un cliente, su historial pasa a ser solo para
  administradores (antes quedaba visible para todos al perder el vínculo con el cliente).
- `GET /api/activities` suma `date_from` y `date_to`.

## Resultado

- 126 tests del backend en verde (incluye los del asistente de la semana 7, que arrancó en paralelo).
- 26 tests de punta a punta en verde (escritorio y 375 px).
- Los tests de punta a punta encontraron un error que los tests con SQLite no veían: Postgres no permite `FOR UPDATE` sobre el lado opcional de un JOIN, y subir fotos fallaba con 500. Ahora se bloquea solo la fila de la propiedad.
- Revisión de capturas a 375 px: títulos largos, miniaturas sin foto, áreas táctiles de 44 px en listas y actividad, y botones de la visita con el mismo estilo.
- Se integró el rediseño visual claro y se pasaron al tema nuevo la tarjeta y la página de Google Calendar.
