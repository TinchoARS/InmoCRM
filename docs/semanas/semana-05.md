# Semana 5 — Agenda personal con Google Calendar

Objetivo: cada usuario ve su propia agenda de visitas y, si quiere, conecta **su** Google Calendar.
Sus visitas se copian solas como eventos (con la dirección, el cliente, su teléfono y el link al CRM)
y Google le avisa en el celular antes de cada una.

## Tareas

| # | Tarea | Peso | Prioridad | Agente | Modelo / effort | Estado |
|---|---|---|---|---|---|---|
| R1 | Research: OAuth de Google, scopes, modo de prueba, API de eventos | S | P0 | Antigravity → WebSearch | — | Hecha (Antigravity sin respuesta en headless; WebSearch) |
| B1 | Conexión por usuario: OAuth con PKCE y `state` firmado, refresh token cifrado (Fernet), migración 0009 | M | P0 | Claude Code | — | Hecha |
| B2 | Sincronización CRM → Google: alta, cambio, reasignación, cancelación y borrado (también en cascada al borrar cliente o propiedad) | M | P0 | Claude Code | — | Hecha |
| B3 | Avisos configurables, "Sincronizar ahora", desconectar (borra eventos futuros y revoca) y acceso revocado | S | P0 | Claude Code | — | Hecha |
| B4 | Tests con Google falso (26 nuevos, 90 en total) | M | P0 | Claude Code | — | Hecha |
| F1 | Tarjeta "Google Calendar" en la Agenda, página de retorno de Google, estado de sincronización en cada visita | M | P0 | Codex | `gpt-6.2-sol` low | Hecha |
| D1 | README: cómo crear las credenciales en Google Cloud y probarlo | S | P1 | Vibe | — | Hecha |
| X1 | Verificación: tests, tsc, build, navegador 375 px y escritorio, review cruzado | M | P0 | Claude Code + Codex | — | Hecha salvo dos puntos: la revisión a 375 px pasa a la semana 6 (con Playwright) y la prueba con una cuenta real de Google queda para cuando estén las credenciales OAuth |

## Decisiones

- **Un solo sentido (CRM → Google).** El CRM es la fuente de verdad. Si alguien mueve el evento en
  Google, el CRM no se entera; si lo borra a mano, se vuelve a crear en el próximo cambio de la visita.
- **Qué se copia:** visitas *programadas* del responsable, desde ayer en adelante. Cancelada → se borra
  el evento. Realizada / no asistió → el evento queda como registro. Reasignada → pasa del calendario
  del responsable anterior al del nuevo (si el nuevo no conectó Google, solo se borra del anterior).
- **Scope mínimo:** `calendar.events.owned` (solo eventos de calendarios propios) + `openid email`.
- **Google nunca rompe la agenda:** si falla, la visita se guarda igual y queda `google_sync_error`;
  "Sincronizar ahora" reintenta. Si Google rechaza el acceso, la conexión pasa a `revocado`.
- **Sin credenciales de Google en el servidor** (`GOOGLE_CLIENT_ID/SECRET`), la integración queda
  apagada y la tarjeta lo indica.
- **Modo de prueba de Google:** mientras la app de Google Cloud esté en "Testing", la conexión vence a
  los 7 días y hay que reconectar; admite hasta 100 usuarios de prueba. Para uso real: publicarla
  ("In production") o, si Zorba usa Google Workspace, tipo "Internal".
- **El retorno de Google va al frontend** (`/dashboard/agenda/google`), que llama a
  `POST /api/google-calendar/callback` por el proxy: el navegador nunca habla con el backend directo.

## API nueva

| Método | Ruta | Qué hace |
|---|---|---|
| `GET` | `/api/google-calendar` | Estado de mi conexión |
| `POST` | `/api/google-calendar/connect` | URL de Google para dar permiso (503 si no está configurado) |
| `POST` | `/api/google-calendar/callback` | `{code, state}` → guarda la conexión y copia las próximas visitas |
| `PATCH` | `/api/google-calendar` | `{reminder_minutes}` (hasta 5, en minutos) y los aplica |
| `POST` | `/api/google-calendar/sync` | Reintenta copiar las próximas visitas |
| `DELETE` | `/api/google-calendar` | Desconecta: borra eventos futuros y revoca el permiso |

`VisitRead` suma `google_synced` y `google_sync_error`.

## Code review cruzado (Codex `gpt-6.2-sol` medium) — corregido

| Hallazgo | Arreglo |
|---|---|
| P1: se seguían escribiendo eventos (con datos del cliente) en el calendario de un usuario desactivado | Solo se crean o actualizan eventos de responsables activos; los existentes se borran |
| Dos pedidos simultáneos podían crear el evento dos veces | Id de evento fijo por visita (`crmvisita{id}`); si ya existe (409) se actualiza y reactiva |
| Reconectar con otra cuenta de Google dejaba eventos huérfanos en la anterior | Al cambiar de cuenta se borran los eventos futuros de la vieja y se olvidan sus ids |
| Una cancelación cuyo borrado fallaba no se reintentaba | "Sincronizar ahora" y reconectar también concilian visitas canceladas o reasignadas con evento |
| Borrar una visita, cliente o propiedad con Google caído dejaba el evento para siempre | Cola `google_pending_deletions`: se reintenta en la próxima sincronización del usuario |
| Reasignar a alguien con acceso revocado no sacaba el evento del responsable anterior | Primero se limpia el calendario anterior, después se informa el error del nuevo |
| Desconectar no revocaba el permiso si fallaba un borrado | Cada borrado es independiente; si Google no confirma la revocación, 502 y la conexión queda para reintentar |
| La sincronización masiva cortaba en 300 visitas | Sin tope |
