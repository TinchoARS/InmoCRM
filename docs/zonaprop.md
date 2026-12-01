# Zonaprop

## Qué hace
- Publicar, actualizar y despublicar propiedades del CRM en Zonaprop desde el detalle de cada propiedad (sección "Portales").
- Traer al CRM las consultas que llegan por Zonaprop: cada consulta crea el cliente (o lo reconoce por email o teléfono), lo marca como interesado en la propiedad y deja la consulta en el historial.
- Argenprop: preparado para sumarse con el mismo esquema; todavía no está implementado.

## Cómo se conecta (una sola vez)
1. Pedir a Zonaprop las credenciales de integrador escribiendo a integracion@ar.quintoandar.com (primero dan credenciales de pruebas, "sandbox"; las de producción después de una validación). También dan el "código de integrador" para el botón de autorización.
2. Cargar en `backend/.env`: `ZONAPROP_CLIENT_ID`, `ZONAPROP_CLIENT_SECRET`, `ZONAPROP_ENVIRONMENT` (`sandbox` o `production`), `ZONAPROP_INTEGRATOR` y reiniciar el backend.
3. En el CRM, como admin, ir a "Portales": cargar el código de la inmobiliaria (lo elegimos nosotros, único), nombre, email y teléfono de contacto que se muestran en los avisos, y el plan por defecto.
4. Tocar el botón de Zonaprop que aparece en esa pantalla e ingresar con un usuario administrador de la cuenta de la inmobiliaria en Zonaprop. Volver y tocar "Verificar". Desde ahí el CRM puede publicar en nombre de la inmobiliaria.

## Publicar una propiedad
- Lo puede hacer quien cargó la propiedad o un admin.
- Requisitos que bloquean: estado disponible o reservada, precio, descripción de al menos 50 caracteres, al menos una foto, cuenta autorizada.
- Recomendaciones: superficie total, ambientes, coordenadas (el mapa del aviso se muestra aproximado).
- La primera vez se elige el plan, el tipo de propiedad según Zonaprop y la ubicación (provincia, localidad, barrio, o a partir de las coordenadas). El título es opcional: si se deja vacío se arma solo.
- Cada aviso consume un aviso disponible del plan; si no quedan, el CRM avisa antes de publicar.
- Si se edita la propiedad o sus fotos, la tarjeta avisa que el aviso quedó desactualizado y se actualiza con "Actualizar aviso" (no gasta otro aviso).
- Despublicar baja el aviso del portal. Borrar una propiedad publicada la despublica primero; si Zonaprop no la baja (o la integración no está configurada), la propiedad no se borra.
- Si Zonaprop rechaza una actualización, el aviso anterior sigue publicado y la tarjeta muestra el motivo.
- El código de la inmobiliaria no se puede cambiar mientras haya avisos publicados con él.
- Las fotos se mandan en su calidad original; Zonaprop las descarga desde una URL pública. Por eso, mientras el CRM corre solo en una computadora de la oficina, Zonaprop no puede bajar las fotos: hace falta el hosting (semana 9) o `PUBLIC_MEDIA_BASE_URL` apuntando a una dirección pública.
- Errores o advertencias de Zonaprop quedan a la vista en la tarjeta; "Consultar estado" pregunta a Zonaprop cómo quedó el aviso (incluye fotos que no pudo descargar).

## Consultas
- Se traen solas al abrir el Inicio y la lista de Clientes (como mucho una vez cada 2 minutos) y con "Traer consultas ahora" en Portales. La primera vez se traen las de los últimos 30 días. Si Zonaprop falla, la próxima vez se vuelve a pedir desde la misma fecha; si hay muchas (más de 1000), se siguen trayendo en las llamadas siguientes.
- Cliente nuevo: origen Zonaprop, estado prospecto, tipo inquilino si la propiedad es de alquiler o comprador si es de venta; su dueño es quien cargó la propiedad. Si la consulta no es de una propiedad del CRM, el cliente queda sin dueño (lo ve el admin).
- Cada consulta se importa una sola vez.
- Con el CRM en internet se puede activar la recepción instantánea (callbacks): Zonaprop avisa en el momento a `/api/portal-hooks/zonaprop/callback` con un secreto compartido (`ZONAPROP_CALLBACK_SECRET`). Se configura con POST `/api/portals/zonaprop/callbacks` (admin) y una URL https.

## Variables

| Variable | Para qué |
|---|---|
| `ZONAPROP_CLIENT_ID` | Credencial de integrador (usuario). |
| `ZONAPROP_CLIENT_SECRET` | Credencial de integrador (contraseña). |
| `ZONAPROP_ENVIRONMENT` | `sandbox` (pruebas) o `production`. |
| `ZONAPROP_INTEGRATOR` | Código del botón de autorización que da Zonaprop. |
| `ZONAPROP_CALLBACK_SECRET` | Secreto largo y aleatorio para validar los callbacks de recepción instantánea. |
| `ZONAPROP_USER_AGENT` | Identificación del CRM ante Zonaprop. Por defecto: `InmoCRM/1.0`. |
| `PUBLIC_MEDIA_BASE_URL` | Dirección pública desde la que Zonaprop descarga las fotos cuando el storage es local; con R2 no hace falta. |

## Pendiente
- Probar contra el sandbox con credenciales reales y confirmar los códigos de características (ambientes, superficies, etc.).
- Hosting público para fotos y recepción instantánea.
- Argenprop.
