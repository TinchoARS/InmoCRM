# Semana 8 — Publicación en portales (Zonaprop) y consultas al CRM

Objetivo: publicar, actualizar y despublicar propiedades en Zonaprop desde el CRM, y que las
consultas que llegan por el portal entren solas como clientes, con su interés y su historial.

Decisiones del usuario (2026-12-01):
- Alcance: publicar y recibir consultas.
- Portales: solo Zonaprop por ahora (es donde la inmobiliaria tiene plan). Argenprop queda
  preparado para cuando contraten un plan: sus credenciales y su documentación las da el ejecutivo
  de cuenta de Argenprop.
- Roomix: no se integra. Es un buscador que toma los avisos de los portales, así que las
  propiedades publicadas en Zonaprop aparecen ahí sin hacer nada.

## Tareas

| # | Tarea | Peso | Prioridad | Agente | Modelo / effort | Estado |
|---|---|---|---|---|---|---|
| R1 | Research: API de Zonaprop (Open Navent), Argenprop y Roomix | M | P0 | Claude Code (Antigravity falló en headless) | — | Hecha |
| B1 | Campos nuevos de la propiedad (ambientes, superficie cubierta, cocheras, antigüedad, expensas, coordenadas) con migración | S | P0 | Claude Code | — | Hecha |
| B2 | Cliente de la API de Zonaprop: token, catálogos con caché, avisos, créditos, consultas; uno simulado para tests | M | P0 | Claude Code | — | Hecha |
| B3 | Cuenta del portal, publicaciones y consultas en la base; endpoints para publicar, actualizar, despublicar y ver el estado | L | P0 | Claude Code | — | Hecha |
| B4 | Consultas: importación por consulta periódica y por callback, con deduplicación, cliente, interés e historial | M | P0 | Claude Code | — | Hecha |
| F1 | Formulario de propiedad con los campos nuevos | S | P0 | Codex | gpt-6.2-sol / low | Hecha |
| F2 | Sección "Portales" en el detalle de la propiedad: estado, publicar, actualizar, despublicar | M | P0 | Codex + Claude Code | gpt-6.2-sol / medium | Hecha |
| F3 | Configuración de Zonaprop para el admin (datos de contacto, plan, asociar la inmobiliaria, créditos) y consultas recientes en el inicio | M | P1 | Codex | gpt-6.2-sol / low | Hecha |
| D1 | Documentación: README, `.env.example` y guía de la integración | S | P2 | Claude Code + Vibe | — | Hecha |
| X1 | Verificación: pytest, tsc, build, e2e, navegador y review cruzado | M | P0 | Claude Code + Codex | gpt-6.2-sol / medium | Hecha |

## Verificación (X1)

- Backend: 178 tests en verde (33 de portales, contra una API de Zonaprop simulada).
- Frontend: `tsc` y `build` sin errores; e2e 37 pasados (mobile 375 px y escritorio), incluido
  el flujo completo de publicar y despublicar con respuestas simuladas del backend.
- Review cruzado de Codex: 11 hallazgos, todos corregidos y con test:
  cursor de consultas que avanzaba antes de terminar (y tandas de más de 1000 consultas),
  cambio de código de inmobiliaria con avisos publicados, borrar una propiedad con aviso online
  sin la integración configurada, rechazo dentro de una respuesta 200 al despublicar o al
  actualizar, avisos "procesando" que no quedaban desactualizados, límite de verificaciones del
  push de activación (público), carrera al crear el interés desde dos consultas, coordenadas con
  coma decimal ("-34,5") que se partían en dos, tope nuevo de superficie que rompía propiedades
  existentes y la carpeta `.next-build` fuera de git.

## Cómo funciona la API de Zonaprop

Zonaprop pertenece a Grupo QuintoAndar (antes Navent). Su API para integradores se llama "Open".

- **Acceso.** Credenciales de integrador (`client_id` y `client_secret`), que se piden por mail a
  integracion@ar.quintoandar.com. Primero se dan las del entorno de pruebas (sandbox), que trae
  inmobiliarias, avisos y créditos de prueba. Las de producción se piden después de probar.
- **Asociar la inmobiliaria.** Además de las credenciales, cada inmobiliaria autoriza al CRM con
  un botón "Login" que provee Zonaprop (un script que se carga en la página de configuración).
  Lo tiene que apretar un usuario administrador o supervisor de la cuenta de Zonaprop.
- **Avisos.** Un mismo `PUT` crea o modifica el aviso; `DELETE` lo pone offline. El código del
  aviso lo elige el CRM (`crm-<id de la propiedad>`). Publicar consume un crédito del plan
  elegido; antes se consultan los créditos disponibles.
- **Catálogos.** Los tipos de propiedad, las características (ambientes, dormitorios, superficie)
  y las ubicaciones (provincia → localidad → barrio) tienen ids propios del portal. El CRM los
  consulta a la API y los guarda en memoria unas horas.
- **Fotos.** Zonaprop descarga cada foto desde una URL pública. En producción las fotos están en
  Cloudflare R2, que es público; en local Zonaprop no puede leerlas.
- **Consultas.** Se leen de dos formas: el CRM las pide a la API cada vez que se abre el inicio o
  la lista de clientes (funciona en local), y Zonaprop las avisa al instante por un callback
  (requiere el CRM publicado en internet, con HTTPS).

## Diseño

- Tablas genéricas por portal (`portal_accounts`, `portal_publications`, `portal_leads`): Argenprop
  se suma con otro cliente de API, sin migrar la base.
- Una propiedad modificada (datos o fotos) queda marcada "con cambios sin enviar" en sus
  publicaciones. El usuario la actualiza en el portal con un botón, sin llamadas al portal en
  cada edición.
- Quién puede publicar: el que cargó la propiedad o un admin (los mismos permisos que editarla).
  La configuración de la cuenta del portal es solo para el admin.
- Una consulta nueva: se busca el cliente por email o por teléfono; si no existe se crea con
  origen "zonaprop", asignado a quien cargó la propiedad. Se agrega el interés por la propiedad
  y una actividad "consulta_portal" con el mensaje. Cada consulta entra una sola vez.
- El callback no tiene sesión de usuario: lo valida un secreto compartido en el encabezado
  `Authorization` (`ZONAPROP_CALLBACK_SECRET`).

## Pendientes que no dependen del código

1. Pedir las credenciales de sandbox a Zonaprop (mail redactado en el resumen de la semana).
2. Con las credenciales: probar contra el sandbox los ids de características y operaciones de
   Argentina (el CRM los toma del catálogo; si alguno no coincide, se ajusta el mapeo).
3. Para recibir consultas al instante y publicar fotos: CRM publicado en internet (semana 9).
4. Argenprop: contratar plan y pedir credenciales y documentación de la API al ejecutivo de cuenta.
