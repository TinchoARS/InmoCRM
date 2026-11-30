# Semana 7 — Asistente de AI dentro del CRM

Objetivo: un chat dentro del CRM que responde consultas sobre clientes, propiedades, agenda y
propuestas, y que puede cargar o modificar datos **solo con la confirmación del usuario**.

Decisiones del usuario (2026-11-30):
- Canal: chat dentro del CRM (WhatsApp, más adelante).
- Autonomía: consulta libre; para crear, editar o borrar muestra lo que va a hacer y espera el OK.
- Modelo: todavía sin definir por costos. Por eso el backend tiene proveedores intercambiables y
  se elige por configuración (ver "Proveedores"). Sin configuración, el asistente queda apagado
  y el resto del CRM funciona igual.

## Tareas

| # | Tarea | Peso | Prioridad | Agente | Modelo / effort | Estado |
|---|---|---|---|---|---|---|
| R1 | Research: precios y calidad de modelos baratos con herramientas | S | P1 | Antigravity (WebSearch si falla) | — | Hecha |
| B1 | Capa de proveedores: Anthropic (SDK oficial), compatible con OpenAI (OpenAI, Gemini, DeepSeek, OpenRouter, Ollama) y uno simulado para tests | M | P0 | Claude Code | — | Hecha |
| B2 | Herramientas del asistente: consultas con los permisos del usuario y acciones que quedan pendientes de confirmación | L | P0 | Claude Code | — | Hecha |
| B3 | Conversaciones, mensajes y acciones en la base (migración), endpoints y límites de uso | M | P0 | Claude Code | — | Hecha |
| F1 | Pantalla del asistente: chat, conversaciones, tarjetas de acción con Confirmar / Cancelar | L | P0 | Codex | gpt-6.2-sol / medium | Hecha |
| D1 | Documentación: README (cómo configurarlo y cuánto cuesta), CLAUDE.md | S | P2 | Vibe | — | Hecha |
| X1 | Verificación: pytest, tsc, build, e2e, navegador y review cruzado | M | P0 | Claude Code + Codex | gpt-6.2-sol / medium | Hecha |

## Diseño

- El asistente actúa **como el usuario que chatea**: mismas reglas de visibilidad y permisos
  (las herramientas llaman a la misma lógica que los endpoints).
- Herramientas de consulta: se ejecutan solas.
- Herramientas que modifican: no se ejecutan; generan una acción pendiente con un resumen en
  español. El usuario la confirma o la cancela desde la interfaz; recién ahí se ejecuta y queda
  en el historial como cualquier cambio.
- Límites para cuidar costos: tope de pasos por mensaje, tope de mensajes por usuario y por día,
  y solo los últimos mensajes de la conversación se mandan al modelo.

## Proveedores

| `ASSISTANT_PROVIDER` | Para | Notas |
|---|---|---|
| `anthropic` | Claude (API de Anthropic) | `ASSISTANT_MODEL` por defecto `claude-opus-5-5`; más barato: `claude-haiku-5-5` o `claude-sonnet-5-5` |
| `openai` | Cualquier API compatible con OpenAI Chat Completions | `ASSISTANT_BASE_URL` + `ASSISTANT_MODEL` (OpenAI, Gemini, DeepSeek, OpenRouter, Ollama local) |
| (vacío) | Asistente apagado | — |

## Resultado

- 136 tests del backend en verde; los del asistente usan un modelo simulado (no llaman a ningún proveedor).
- 30 tests de punta a punta en verde (escritorio y 375 px), incluido el chat: consulta, acción pendiente, confirmación y enlace al cliente creado. El backend de los e2e reemplaza al proveedor por un modelo simulado determinista.
- El consumo se registra en `assistant_usage` (independiente de las conversaciones): el límite diario no se puede saltear borrando chats ni con pedidos simultáneos, y lo que falla en el proveedor no se cobra.
- Confirmar una acción guarda el cambio en el CRM y el estado de la acción en el mismo commit.
- Editar un cliente (desde la pantalla o desde el asistente) queda en el historial como `cliente_actualizado`, con los campos que cambiaron pero sin sus valores.
- Research de costos (Antigravity, precios de Claude verificados contra la documentación oficial): ver `docs/asistente.md`. Con unos 50 mensajes por día, claude-haiku-5-5 o gpt-6-luna cuestan entre USD 2 y 4 por mes.
- Review cruzado con Codex (8 hallazgos, todos resueltos): la tarjeta muestra todos los datos que se van a guardar; un null que el endpoint ignora ya no se ofrece como cambio; la conexión a la base se suelta mientras se espera al proveedor; el fallo al confirmar vuelve a tomar el lock antes de marcar la acción; editar solo notas de visitas y propuestas queda en el historial (sin su contenido); respuestas inválidas del proveedor dan 502 sin consumir cupo; en listados largos se acortan las notas antes de cortar registros; el enlace de una visita lleva al cliente (pestaña Visitas).
- Pendiente del usuario: elegir proveedor y modelo y cargar la clave en `backend/.env`. Sin eso el asistente se muestra como no configurado.
