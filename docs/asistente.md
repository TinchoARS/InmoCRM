# Asistente de AI

## Qué hace
- Chat dentro del CRM (menú "Asistente", `/dashboard/asistente`). Cada usuario ve solo sus conversaciones.
- Consultas (buscar clientes y propiedades, ver visitas, propuestas, intereses, actividad, resumen del día): se responden en el momento, con los permisos del usuario.
- Cambios (crear o editar clientes y propiedades, agendar o modificar visitas, cargar propuestas, intereses y notas): el asistente los propone como tarjetas y no se hacen hasta que el usuario toca "Confirmar". Se ejecutan con sus permisos y quedan en el historial del CRM.
- No borra nada. Si un cambio falla al confirmar (permisos, datos que cambiaron, visita superpuesta), la tarjeta muestra el motivo.
- Límite diario de mensajes por usuario (`ASSISTANT_DAILY_LIMIT`, 150 por defecto). Borrar una conversación no devuelve cupo. Si el proveedor falla, el mensaje no se cuenta.

## Configuración

Variables en `backend/.env` (ver `backend/.env.example`). Sin `ASSISTANT_PROVIDER` el asistente queda apagado y el resto del CRM funciona igual.

| Variable | Para qué |
|---|---|
| `ASSISTANT_PROVIDER` | `anthropic` (API de Claude, SDK oficial, con prompt caching) u `openai` (cualquier API compatible con OpenAI Chat Completions). |
| `ASSISTANT_API_KEY` | clave del proveedor (en Ollama local puede quedar vacía). |
| `ASSISTANT_MODEL` | modelo. Con `anthropic`, vacío usa `claude-opus-5-5`. Con `openai` es obligatorio. |
| `ASSISTANT_BASE_URL` | solo con `openai`. Ejemplos: `https://api.openai.com/v1`, `https://api.deepseek.com/v1`, `https://generativelanguage.googleapis.com/v1beta/openai/`, `https://api.mistral.ai/v1`, `http://localhost:11434/v1` (Ollama). |
| `ASSISTANT_EFFORT` | esfuerzo de razonamiento en Claude (`low`, `medium`, `high`). Por defecto `medium`. |
| `ASSISTANT_MAX_TOKENS` | tope de tokens de salida por llamada al modelo (16000) |
| `ASSISTANT_MAX_STEPS` | tope de llamadas al modelo por mensaje (8) |
| `ASSISTANT_DAILY_LIMIT` | mensajes por usuario y por día (150) |
| `ASSISTANT_HISTORY_MESSAGES` | mensajes anteriores de la conversación que se le mandan al modelo (20) |

Después de cambiar el `.env` hay que reiniciar el backend.

## Costos estimados

Supuestos: 50 mensajes por día entre todos (1.500 por mes), cada mensaje hace unas 3 llamadas al modelo de ~6.000 tokens de entrada y ~400 de salida. Precios de noviembre de 2026 en USD por millón de tokens; verificarlos en la página de cada proveedor antes de decidir.

| Modelo | Entrada | Salida | Costo por mes aprox. | Notas |
|---|---|---|---|---|
| claude-haiku-5-5 (anthropic) | 0,10 | 0,50 | 2 a 4 | El más barato de Claude. Recomendado para empezar. |
| claude-sonnet-5-5 (anthropic) | 2 | 10 | 45 a 70 | Más preciso en pedidos de varios pasos. |
| claude-opus-5-5 (anthropic) | 4 | 20 | 90 a 145 | El más capaz; caro para este uso. |
| gpt-6-luna (openai) | 0,10 | 0,50 | 2 a 4 | Precio similar a Haiku. |
| deepseek-flash (openai, api.deepseek.com) | 0,15 a 0,30 | 0,60 a 1,20 | 3 a 6 | Más barato en horario de Argentina (tarifa fuera de pico). |
| gemini-3.8-flash (openai, Google) | 0,75 | 3,75 | 18 a 27 | Precio promocional hasta el 31/12/2026, después el doble. El plan gratis usa los datos para entrenar: no usarlo con datos de clientes. |
| Ollama local (qwen3:8b o 14b) | 0 | 0 | 0 | Necesita una PC con placa de video de 8 a 24 GB. |

- El rango bajo de cada costo asume que el proveedor cachea el prompt fijo (con Claude lo hace el backend solo).
- El consumo real de tokens por mensaje queda guardado en la tabla `assistant_usage` (modelo, tokens de entrada y salida) para controlar el gasto.
- Recomendación: empezar con claude-haiku-5-5 o gpt-6-luna y subir de modelo solo si se equivoca seguido.

## Seguridad
- El asistente usa los mismos permisos que el usuario: no ve ni cambia nada que el usuario no pueda.
- Los datos que devuelven las herramientas se tratan como datos, no como instrucciones.
- Las claves del proveedor viven solo en el `.env` del backend; el navegador nunca las ve.
- Los datos de clientes se mandan al proveedor elegido: revisar su política de privacidad y retención.
