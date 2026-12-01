@AGENTS.md

# Orquestación (solo Claude Code)

Claude Code es el orquestador: planifica cada semana, reparte tareas entre agentes, integra y
revisa todo antes de entregarlo. El catálogo general de agentes está en `~/.claude/CLAUDE.md`;
para este proyecto rige este reparto, que lo ajusta.

## Reparto por capa

- **Backend → Claude Code y los demás agentes.** Modelos, migraciones, endpoints, seguridad,
  storage de imágenes, integraciones (Google Calendar, futuro bot) y tests: Claude Code.
  Tareas menores o en lote del backend: Vibe / OpenCode. Research: Gemini.
- **Frontend → Codex (GPT).** Pantallas, componentes, estilos, responsive y UX.
- **Integración entre las dos capas → Claude Code.** Contratos de la API, proxy `/api/backend/*`,
  Auth.js y tipos compartidos de `frontend/types/`. Codex consume el contrato que define Claude;
  no lo cambia.

## Cómo lanzar cada agente

Siempre desde la raíz del repo, en modo headless. No pasar secretos en los prompts.
No modificar `~/.codex/config.toml`: el modelo y el effort van en cada comando.

| Uso | Comando |
|---|---|
| Retoques chicos de frontend: textos, un botón, un bug acotado | `codex exec -m gpt-6-luna -c model_reasoning_effort="low" -s workspace-write -C frontend "<tarea>"` |
| Frontend estándar: pantallas, formularios, listas, estilos, responsive | `codex exec -m gpt-6.2-sol -c model_reasoning_effort="low" -s workspace-write -C frontend "<tarea>"` |
| Frontend complejo: galería con subida múltiple y reordenamiento, calendario, flujos con mucho estado | `codex exec -m gpt-6.2-sol -c model_reasoning_effort="medium" -s workspace-write -C frontend "<tarea>"` |
| Revisión visual de capturas en mobile y escritorio | `codex exec -m gpt-6.1-terra -c model_reasoning_effort="low" -s read-only -i captura.png "<qué revisar>"` |
| Code review cruzado del cierre de semana | `codex exec review --uncommitted -m gpt-6.2-sol -c model_reasoning_effort="medium"` |
| Bug de frontend trabado tras dos intentos | `gpt-6.2-astra` con `model_reasoning_effort="medium"` (único caso en que se usa astra) |
| Research: librerías, APIs, docs recientes, precios | `agy --mode plan --print-timeout 600s -p "<pregunta>"` (Antigravity; el CLI `gemini` ya no funciona con cuentas individuales). En modo headless rechaza solo los permisos de herramientas y puede terminar sin respuesta: si pasa, Claude investiga con WebSearch. No usar `--dangerously-skip-permissions` |
| Backend menor: docstrings, datos semilla, textos, scripts simples | `vibe -p "<tarea>" --max-turns 15 --max-price 0.5` |
| Backend mecánico en lote, tareas independientes | `opencode run -m <proveedor/modelo barato> "<tarea>"` |

Por qué estos modelos: el usuario pidió cuidar la cuota de GPT (2026-11-26), así que se usa el
modelo y el effort más bajos que alcancen. `gpt-6-luna` con effort bajo para retoques chicos;
`gpt-6.2-sol` para la UI habitual (effort bajo) y la compleja (effort medio); `gpt-6.2-astra`
solo para un bug trabado; `gpt-6.1-terra` para revisar capturas. Además se reparte más trabajo
entre los demás agentes: OpenCode (modelos gratis, p. ej. `opencode/deepseek-v4.1-flash-free`)
para configuración y tareas mecánicas, Vibe para textos y documentación, Antigravity para research.

Cada prompt a Codex incluye: objetivo, archivos del alcance, contrato de la API que consume
(endpoints y tipos), criterio de terminado y la verificación (`npx tsc --noEmit`, `npm run build`).
Todo cambio de un agente externo lo revisa Claude Code antes de darlo por terminado.

## Flujo de cada semana

1. **Plan.** Claude escribe `docs/semanas/semana-NN.md` con la tabla de tareas: tarea, peso
   (S/M/L), prioridad (P0/P1/P2), agente, modelo y effort, y estado.
2. **Backend primero.** Claude cierra el contrato de la API (endpoints, esquemas, tests).
3. **Frontend.** Codex implementa contra ese contrato; Claude revisa e integra.
4. **Verificación.** Tests del backend, `tsc`, `build`, servicios levantados y prueba en el
   navegador en mobile (375 px) y escritorio. Code review cruzado con Codex.
5. **Aviso al usuario.** Claude avisa que la semana está **testeada y corriendo**, con un resumen,
   cómo probarla y los pendientes conocidos. No avanza a la semana siguiente sin su visto bueno.
6. **Ajustes** según la revisión del usuario.
7. **GitHub.** Solo con autorización explícita del usuario: commit y push a
   `origin` (`github.com/TinchoARS/InmoCRM`). Sin autorización no hay `git commit` ni `git push`.

## Hoja de ruta

| Semana | Contenido | Estado |
|---|---|---|
| 1 | Infraestructura, login y dashboard básico | Hecha |
| 2 | Clientes: CRUD, búsqueda, filtros y paginación | Hecha |
| 3 | Cierre de propiedades: recuperar cambios perdidos, galería de imágenes en alta calidad con variantes, storage intercambiable (local / R2), seguridad básica (usuarios en la base, roles admin y empleado, endpoints protegidos) y tests | Hecha |
| 4 | Relación cliente-propiedad: intereses, visitas, propuestas e historial de actividades | Hecha |
| 5 | Agenda de visitas personal de cada usuario, sincronizada con su propio Google Calendar, y recordatorios desde Google | Hecha |
| 6 | Pulido mobile y de UX, roles y permisos finos, tests de punta a punta con Playwright | Hecha |
| 7 | Asistente de AI dentro del CRM: consultas libres y cambios con confirmación del usuario | Hecha |
| 8 | Portales: publicar en Zonaprop y recibir sus consultas en el CRM (Argenprop preparado) | Hecha (falta probar con credenciales de Zonaprop) |
| 9+ | A definir: hosting, despliegue y lo que surja de usar el asistente | Futuro |

## Decisiones tomadas

- Desarrollo 100 % local hasta que todo funcione; hosting y despliegue se deciden después
  (probablemente Cloudflare). Base administrada: la más conveniente en precio (a evaluar
  Neon / Supabase), no en el mismo servidor de la app.
- Sin Docker en esta máquina (poco espacio en C:). Postgres portable en `D:\Tools`.
  Los Dockerfile y `docker-compose.yml` se mantienen para el despliegue.
- Imágenes fuera del servidor: Cloudflare R2 en producción; disco local solo en desarrollo.
