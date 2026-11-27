# Semana 3 — Cierre de propiedades, galería de imágenes y seguridad básica

Objetivo: propiedades con galería de fotos en alta calidad (original + variantes livianas),
storage intercambiable (local / Cloudflare R2), usuarios reales con roles `admin` y `empleado`,
API protegida y todo corriendo sobre Postgres local.

## Tareas

Peso: S (< 2 h) · M (medio día) · L (un día o más). Prioridad: P0 imprescindible · P1 importante.

| # | Tarea | Peso | Prio | Agente | Modelo / effort | Estado |
|---|---|---|---|---|---|---|
| B1 | Recuperar los cambios sin commit de la copia anterior (validación de propiedades, borrado de imágenes, `test_properties.py`, ajustes de Docker) | S | P0 | Claude | — | Hecha |
| B2 | Desarrollo sobre Postgres local; arreglar `alembic.ini`; sacar `run-logs/` de git | S | P0 | Claude | — | Hecha |
| B3 | Usuarios en la base con contraseña encriptada, roles, login contra la base, token validado en todos los endpoints, gestión de usuarios (solo admin), script para crear el primer admin | L | P0 | Claude | — | Hecha |
| B4 | Proxy `/api/backend/*` en Next + Auth.js con el token solo del lado servidor y vencimiento alineado | M | P0 | Claude | — | Hecha |
| B5 | Galería: modelo `PropertyImage` + migración, storage `local`/`s3`, variantes WebP (1600 px y 480 px), soporte de fotos de celular, límites de tamaño y cantidad, endpoints para subir, ordenar, elegir portada y borrar | L | P0 | Claude | — | Hecha |
| B6 | Alta y edición de propiedades por JSON con validación (las fotos van aparte) | S | P0 | Claude | — | Hecha |
| B7 | Research: fotos de celular (HEIC), límites razonables, R2 (precio y forma de subida) | S | P1 | Claude | WebSearch (Antigravity headless no pudo ejecutar) | Hecha |
| B8 | Tests del backend: auth, permisos, usuarios, galería | M | P0 | Claude | — | Hecha |
| F1 | Galería en la UI: subida múltiple con progreso, cámara del celular, reordenar, elegir portada, borrar, visor a pantalla completa | L | P0 | Codex | `gpt-6.2-astra` / high | Hecha |
| F2 | Formulario de propiedades contra la API JSON, errores por campo | M | P0 | Codex | `gpt-6.2-sol` / medium | Hecha |
| F3 | Pantalla de usuarios (solo admin): lista, alta, desactivar, cambiar rol, resetear contraseña | M | P1 | Codex | `gpt-6.2-sol` / medium | Hecha |
| F4 | Sesión vencida → volver al login; menú según rol | S | P1 | Codex | `gpt-6.2-sol` / medium | Hecha |
| F5 | Revisión responsive en 375 px de dashboard, clientes y propiedades | M | P1 | Codex | `gpt-6.2-sol` / medium (Codex C); capturas revisadas por Claude | Hecha |
| R1 | Code review cruzado de la semana | M | P0 | Codex | `gpt-6.2-astra` / high | Hecha (22 hallazgos: 20 corregidos, 2 descartados) |
| R2 | Correcciones de la revisión: backend e integración | M | P0 | Claude | — | Hecha |
| R3 | Correcciones de la revisión: retoques de UI | S | P1 | Codex | `gpt-6-luna` / low | Hecha |
| R4 | Config de ejemplo y compose | S | P1 | OpenCode | `opencode/deepseek-v4.1-flash-free` | Hecha |
| R5 | README: límites, sesiones y despliegue | S | P2 | Vibe | `--max-turns 15 --max-price 0.5` | Hecha |
| R6 | Research: límites de body en Next y Cloudflare, subida directa a R2 | S | P1 | Antigravity | `--mode plan` | Hecha |
| V1 | Verificación final (tests, tsc, build, navegador mobile y escritorio) y aviso al usuario | M | P0 | Claude | — | Hecha |

Orden: B1 → B2 → B3/B6 → B4 → B5 → B8 (cierra el contrato) → F1–F5 → R1 → V1.

## Decisiones de la semana (para revisar con el usuario)

- Borrar clientes y propiedades: solo `admin`. El `empleado` crea y edita, y también gestiona
  las fotos (subir, ordenar, portada y borrar), porque es quien está en la calle sacándolas.
- Las fotos se sirven por URL pública con nombre aleatorio (en R2, bucket público o dominio
  propio). No contienen datos de clientes.
- Contraseñas con bcrypt directo y tokens con PyJWT (`passlib` no es compatible con bcrypt 5
  y `python-jose` tiene vulnerabilidades conocidas). El token dura 12 h, igual que la sesión.
- Límites de fotos: 25 MB por archivo, 20 por subida, 60 por propiedad. Se conserva el original;
  HEIC/AVIF se convierten a JPEG de calidad 92.
- R2: USD 0,015 por GB al mes con 10 GB gratis y sin costo de salida. 60 fotos de ~6 MB por
  propiedad son ~0,4 GB: cientos de propiedades entran en el plan gratuito o cuestan centavos.

## Notas

- Frontend en dos tandas paralelas de Codex con archivos separados: A (propiedades y galería,
  `gpt-6.2-astra`/high) y B (usuarios, menú, sesión y login, `gpt-6.2-sol`/medium).
- `frontend/Dockerfile` no existe todavía; se agrega cuando se defina el despliegue.
- A pedido del usuario se baja el modelo y el effort de GPT y se reparte más trabajo entre
  OpenCode, Vibe y Antigravity (ver tabla de `CLAUDE.md`). R3 costó ~16 k tokens contra ~70–88 k
  de las tandas anteriores.

## Revisión cruzada (R1)

Corregido: `SECRET_KEY` obligatoria; límite de 95 MB por request y token exigido antes de leer un
multipart; tandas del frontend de hasta 20 fotos y 90 MB; bloqueo de la fila de la propiedad al
tocar la galería y de los admins al quitar el último; fotos procesadas de a una; tope de píxeles
antes de decodificar; esquemas de lectura sin límites de escritura; `token_version` (cambiar la
contraseña cierra las sesiones) y rol por defecto `empleado` en la base (migración 0005); la sesión
del frontend relee el usuario cada 60 s; cookie segura deducida del request; email duplicado
simultáneo → 409; nombres recortados; CLI con las reglas de la API; mensaje de error de subida;
"Cancelar subida" oculto al 100 %; WhatsApp solo con código de país; HEIC en el selector;
cierre de sesión sin la redirección de next-auth; `MEDIA_BASE_URL` configurable en compose.

Descartado: migrar un volumen de Postgres 16 existente (nunca se desplegó) y la migración de
portadas viejas de 0004 (la base local se creó de cero, no hay portadas previas).

## Ajustes pedidos en la revisión del usuario (2026-11-26)

| # | Ajuste | Peso | Prio | Agente | Modelo / effort | Estado |
|---|---|---|---|---|---|---|
| A1 | Editar el email de un usuario (409 si está repetido) | S | P0 | Claude + Codex F | — / `gpt-6.2-sol` low | Hecha |
| A2 | Propiedades sin título: se identifican por la dirección (migración 0006) | S | P0 | Claude + Codex E | — / `gpt-6.2-sol` medium | Hecha |
| A3 | Registrar y mostrar quién cargó cada propiedad; filtro "Solo las mías" | M | P0 | Claude + Codex E | — / `gpt-6.2-sol` medium | Hecha |
| A4 | Estado según la operación (venta / alquiler / temporario), validado en el backend | S | P0 | Claude + Codex E | — / `gpt-6.2-sol` medium | Hecha |
| A5 | Filtros por pasos: operación → estado → dormitorios, baños y m² | M | P0 | Claude + Codex E | — / `gpt-6.2-sol` medium | Hecha |
| A6 | Sacar "Sacar foto" por ahora | S | P1 | Codex E | `gpt-6.2-sol` medium | Hecha |
| A7 | Dashboard: "Ir" al lado de cada módulo, "Mis propiedades", agenda personal | S | P1 | Claude + Codex F | — / `gpt-6.2-sol` low | Hecha |
| A8 | Más cómodo en el celular: filtros plegables, galería en 2 columnas | M | P1 | Codex E y F | `gpt-6.2-sol` | Hecha |
| A9 | Datos de ejemplo para probar filtros (`python -m app.cli seed-demo`) | S | P2 | OpenCode | `deepseek-v4.1-flash-free` | Hecha |
| A10 | README: filtros, estados, email, dashboard | S | P2 | Vibe | `--max-price 0.5` | Hecha |
| A11 | Revisión visual de capturas en 375 px | S | P1 | Codex | `gpt-6.1-terra` low | Hecha |
| A12 | Densidad en el celular según A11: encabezado de 57 px, propiedades en filas con miniatura (~5 por pantalla), clientes compactos con acciones de ícono de 44 px, galería con `srcset` | M | P1 | Codex G + Claude | `gpt-6.2-sol` low | Hecha |

## Pendientes conocidos (para la semana 6 o el despliegue)

- Filtros de propiedades y clientes ocupan mucho alto en el celular; la galería va en una columna.
- La agenda del dashboard es de muestra hasta la semana 5.
- Producción: Cloudflare corta en 100 MB y espera la respuesta hasta 125 s. Antes de desplegar,
  evaluar subir las fotos directo a R2 con URL prefirmada y generar las variantes en segundo plano.
