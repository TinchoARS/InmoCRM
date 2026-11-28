# Semana 4 — Relación cliente-propiedad

Objetivo: registrar qué clientes se interesan por qué propiedades, agendar visitas, cargar
propuestas y guardar el historial de todo lo que pasa con cada cliente y cada propiedad. El
historial también es la base para el bot de AI (semana 7+): toda acción queda registrada con
quién la hizo y cuándo.

## Tareas

| # | Tarea | Peso | Prio | Agente | Modelo / effort | Estado |
|---|---|---|---|---|---|---|
| B1 | Modelos y migración 0007: intereses, visitas, propuestas y actividades | M | P0 | Claude | — | Hecha |
| B2 | API `/api/interests`, `/api/visits`, `/api/proposals`, `/api/activities` con historial automático | L | P0 | Claude | — | Hecha |
| B3 | Choque de horarios en visitas del mismo usuario (409, se puede agendar igual) | S | P1 | Claude | — | Hecha |
| B4 | Dashboard: agenda personal con las próximas visitas y propuestas pendientes | S | P0 | Claude | — | Hecha |
| B5 | Tests de todo lo anterior | M | P0 | Claude | — | Hecha |
| B6 | `seed-demo` con intereses, visitas, propuestas y notas de ejemplo | S | P2 | OpenCode | `deepseek-v4.1-flash-free` | Hecha |
| C1 | Tipos y clientes de la API en el frontend (`types/crm.ts`, `lib/crm-api.ts`, `ApiError.body`, `GET /api/users/options`) | S | P0 | Claude | — | Hecha |
| F1 | Componentes de relación (formularios de visita, propuesta, interés y nota; historial) y ficha del cliente `/dashboard/clientes/[id]` | L | P0 | Codex | `gpt-6.2-sol` medium | Hecha |
| F2 | Ficha de propiedad con interesados, visitas, propuestas e historial; página Agenda; dashboard y menú | M | P0 | Codex | `gpt-6.2-sol` low | Hecha |
| F3 | Revisión visual de capturas en 375 px | S | P1 | Codex | `gpt-6.1-terra` low | Parcial: QA en Chrome de escritorio; la revisión a 375 px pasa a la semana 6 |
| R1 | Code review cruzado | S | P1 | Codex | `gpt-6.2-sol` medium | Hecha |
| D1 | README: módulo de relación y agenda | S | P2 | Vibe | `--max-price 0.5` | Hecha |
| X1 | Research para la semana 5: Google Calendar por usuario (OAuth, tokens, sincronización) | S | P1 | Antigravity → Claude | `--mode plan` (sin respuesta en headless; lo hace Claude con WebSearch al iniciar la semana 5) | Pendiente |

## Decisiones

- **Interés:** un cliente tiene como mucho un interés por propiedad (nivel alto, medio o bajo y
  una nota). Agendar una visita o cargar una propuesta lo crea solo si todavía no existe.
- **Visitas:** tienen un responsable (por defecto, quien la agenda). Esa es la agenda personal
  que en la semana 5 se sincroniza con el Google Calendar del responsable. Estados: programada,
  realizada, cancelada y no asistió. Al cerrarla se puede cargar el resultado.
- **Choque de horarios:** si el responsable ya tiene una visita programada que se superpone, la
  API responde 409 con la visita en conflicto; el frontend ofrece "Agendar igual".
- **Propuestas:** monto y moneda; estados pendiente, contraoferta, aceptada, rechazada y retirada.
  Aceptar una propuesta no cambia sola el estado de la propiedad (se decide a mano).
- **Historial:** las acciones sobre intereses, visitas y propuestas generan actividades
  automáticas, que no se pueden borrar. Las manuales (nota, llamada, WhatsApp, email, reunión)
  las puede borrar su autor o un admin. Si se borra un cliente o una propiedad, sus actividades
  se conservan con el texto original.
- **Borrar:** visitas y propuestas, solo admin (lo normal es cancelarlas o retirarlas).
  Intereses, cualquier usuario.
- **Horarios:** se guardan con zona horaria (UTC en la base); los textos del historial se
  escriben en hora de Argentina (UTC−3).
- La agenda del dashboard pasa a mostrar las próximas visitas del usuario. "Solicitudes" se
  reemplaza por "Propuestas pendientes".

## Notas de la semana

- Codex F1 levantó un `next start` en el puerto 3001 aunque el prompt lo prohibía; compartía
  `.next` con el servidor de desarrollo y provocó un 500. Se cerró, se borró `.next` y se
  reinició el dev server. Desde F2 el prompt lo prohíbe de forma explícita y explica por qué.
- `seed-demo` (OpenCode) se corrigió en la revisión: las visitas y propuestas de ejemplo ahora
  crean el interés como lo hace la API, y no registra cambios de nivel "medio → medio".
- Antigravity en modo headless terminó sin respuesta (permiso de herramientas denegado): la
  investigación de Google Calendar se hace con WebSearch al empezar la semana 5.
- Code review cruzado (Codex, sol medium) y lo que se corrigió:
  - Montos de propuesta: "120.000" se guardaba como 120. Ahora se acepta el formato argentino
    (punto de miles, coma decimal) y se rechaza lo ambiguo ("120.5").
  - El formulario de visita usaba la zona horaria del dispositivo: ahora siempre es hora de
    Buenos Aires, igual que la agenda y las tarjetas.
  - Choque de horarios: la verificación y el alta quedan serializadas por responsable
    (bloqueo de su fila en Postgres), así dos altas simultáneas no se saltean el 409.
  - Interés automático: se crea en un savepoint; si otra solicitud lo creó a la vez, se reutiliza.
  - Borrar una visita o propuesta (solo admin) queda registrado en el historial con quién lo hizo
    (`visita_eliminada`, `propuesta_eliminada`). Los cambios de duración también se registran.
  - Las confirmaciones de borrado de cliente y propiedad avisan que se van sus intereses, visitas
    y propuestas (el historial queda).
  - `seed-demo` solo cuelga relaciones de las propiedades de ejemplo, no de propiedades reales.
- Verificación: pytest 57 en verde, `tsc` y `npm run build` sin errores, prueba de punta a punta de
  la API contra Postgres. Pendiente: QA visual en el navegador (375 px y escritorio) y F3 (revisión
  de capturas), porque la extensión de Chrome no estaba conectada.

## Ajustes pedidos por el usuario (2026-11-27)

| Id | Tarea | Peso | Prio | Agente | Modelo / effort | Estado |
|---|---|---|---|---|---|---|
| A1 | Clientes: tipos comprador / inquilino / propietario; orígenes web / zonaprop / facebook / whatsapp / referido; obligatorios nombre y teléfono (apellido opcional) | S | P0 | Claude | — | Hecha |
| A2 | Cada cliente le pertenece a quien lo carga; el dueño lo comparte con compañeros (`PUT /api/clients/{id}/shares`). Intereses, visitas, propuestas, historial y dashboard respetan esa visibilidad | M | P0 | Claude | — | Hecha |
| A3 | Propietarios: vincular propiedades existentes (`property_ids`), una sola por propiedad, con historial; la propiedad muestra su propietario | M | P0 | Claude | — | Hecha |
| A4 | UI de A1–A3: formulario, filtros, compartir, propiedades del propietario | M | P0 | Codex | gpt-6.2-sol / low | Hecha |
| A5 | README: documentar visibilidad, compartir y propietarios | S | P2 | Vibe | — | Hecha |

Decisiones:
- El admin también arranca viendo solo sus clientes, pero puede pasar a "Todos" (`scope=all`) y abrir
  cualquiera (para reasignar los de alguien que se va). Un empleado nunca ve clientes ajenos: la API
  responde 404, como si no existieran.
- Una visita asignada a alguien la ve aunque el cliente no sea suyo (es su agenda).
- Borrar un cliente: su dueño o un admin (antes, solo admin). Compartir: su dueño o un admin.
- Migración 0008: los clientes existentes quedan a nombre del primer admin; vendedor e inversionista
  pasan a comprador; portal → zonaprop, walk_in → referido, otro → web.
