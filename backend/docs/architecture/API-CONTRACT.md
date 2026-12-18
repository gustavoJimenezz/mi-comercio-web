# Contrato de la API REST — POS genérico

Versión del esquema: migración Alembic `0007_device_auth_days`.
Código fuente: `backend/infrastructure/web/routers/`. Hay documentación interactiva (OpenAPI) en `/api/docs`.

## Índice

1. [Convenciones generales](#1-convenciones-generales)
2. [Autenticación — `/api/auth`](#2-autenticación--apiauth)
3. [Configuración — `/api/settings`](#3-configuración--apisettings)
4. [Punto de venta — catálogo y ventas](#4-punto-de-venta--catálogo-y-ventas)
5. [Caja — `/api/cash`](#5-caja--apicash)
6. [Administración — catálogo](#6-administración--catálogo)
7. [Administración — stock](#7-administración--stock)
8. [Administración — categorías](#8-administración--categorías)
9. [Administración — medios de pago](#9-administración--medios-de-pago)
10. [Administración — ventas, usuarios y equipos](#10-administración--ventas-usuarios-y-equipos)
11. [Importación masiva — `/api/import`](#11-importación-masiva--apiimport)
12. [Tipos compartidos](#12-tipos-compartidos)
13. [Flujo típico de una caja](#13-flujo-típico-de-una-caja)
14. [Reportes — `/api/reports`](#14-reportes--apireports)

---

## 1. Convenciones generales

### Base y formato
- Todos los endpoints cuelgan de `/api`.
- **Ruta base del despliegue** (spec 001 de la raíz, RF-27 y RF-28): en producción la app se sirve bajo una ruta base, por ejemplo `https://<dominio>/mi-comercio/`, y la API queda en `<ruta base>/api`. Las rutas de este contrato son relativas a esa ruta base. En desarrollo no hay ruta base: `http://localhost:8000/api`.
  - La ruta base es el path de `PUBLIC_BASE_URL`. El proxy (nginx) se la quita a cada pedido antes de pasarlo a la app, así que el backend atiende siempre `/api/...`.
  - El backend la agrega en lo que devuelve al navegador: el `Path` de las cookies, las redirecciones del login con Google, `avatar_url` y `/api/docs`.
- Request y response son `application/json`, salvo la importación (`multipart/form-data`).
- Las fechas y horas van en ISO 8601 sin zona horaria: `"2026-12-03T22:13:37.123456"` es hora local del servidor. Las fechas solas van como `YYYY-MM-DD`.

### Números: siempre como `string`
Los montos y las cantidades **nunca viajan como `number`**. Esto evita errores de punto flotante.

| Tipo | Precisión | Ejemplos |
|------|-----------|----------|
| Monto (ARS) | 2 decimales | `"1250.50"`, `"0.00"` |
| Cantidad / stock | 3 decimales | `"2.000"`, `"0.350"` |
| Margen % | hasta 4 decimales | `"35.0000"`, `"87.5000"` |

- En los requests se acepta cualquier decimal válido (`"2"`, `"0.35"`, `"1250.5"`) y el servidor lo redondea con `ROUND_HALF_UP`.
- El separador decimal es el punto. La coma no se acepta.
- Si el valor no es numérico, la respuesta es **422**.

### Sesión y autenticación
La autenticación tiene dos capas, cada una con su cookie (HttpOnly, `SameSite=Lax`, `Secure` en producción, `Path=<ruta base>` o `/` sin ruta base). Las cookies solo llevan un token aleatorio; equipo y sesión se validan contra la base en cada request.

| Cookie | Capa | Cómo se obtiene | Duración |
|--------|------|-----------------|----------|
| `pos_device` | Equipo autorizado | Ingreso con una cuenta Google habilitada (`/api/auth/google/login`) | `device_auth_days` días desde la autorización (7 por defecto, configurable en `/api/settings`), o hasta que un admin la revoque |
| `pos_session` | Usuario | `POST /api/auth/login` con usuario + PIN, desde un equipo autorizado | 12 h; se bloquea tras `idle_timeout_minutes` sin actividad |

- El cliente tiene que enviar las cookies en cada request (`credentials: 'include'`).
- El rol se lee siempre de la base: desactivar un usuario o revocar un equipo tiene efecto inmediato.
- 5 PIN incorrectos seguidos bloquean al usuario 5 minutos (**429**). Vale para login, desbloqueo y supervisor.
- CORS habilitado para `http://localhost:5173` (dev de Vite).
- En este documento, la columna **Auth** de cada endpoint dice qué permiso pide:
  - `público`: sin equipo ni sesión.
  - `device`: equipo autorizado, sin sesión de usuario.
  - `auth`: sesión de cualquier usuario, desbloqueada.
  - `admin`: sesión con rol `admin`, desbloqueada.

### Autorización de supervisor
Algunas acciones de un operador (rol distinto de `admin`) requieren que un administrador presente las autorice con su PIN, dentro del mismo request y sin cambiar la sesión. Se envía en el campo `supervisor` del body:

```json
{ "supervisor": { "user_id": 1, "pin": "1234" } }
```

- Si quien opera es admin, `supervisor` se ignora y puede omitirse.
- Acciones que lo exigen: anular una venta (`POST /api/sales/{id}/cancel`) y los egresos de caja (`POST /api/cash/movements` con `EXPENSE`, `WITHDRAWAL` o `SUPPLIER_PAYMENT`).
- Errores: **403** si falta o el usuario indicado no es admin, **401** si el PIN es incorrecto, **429** si el admin está bloqueado por intentos.
- Quien autorizó queda registrado (`cancel_authorized_by_name`, `authorized_by_name`).

### Errores
Los errores de negocio responden con este formato:

```json
{ "detail": "Stock insuficiente para 'Queso cremoso': disponible=0.200, requerido=0.350" }
```

Los errores de validación de esquema de Pydantic (un campo faltante o con tipo incorrecto) responden **422** con `detail` como lista:

```json
{ "detail": [ { "type": "missing", "loc": ["body", "payments"], "msg": "Field required" } ] }
```

| Código | Significado |
|--------|-------------|
| 400 | Datos inválidos para la regla de negocio (ej: nombre vacío, código de barras duplicado) |
| 401 | Equipo no autorizado, sin sesión, o PIN incorrecto |
| 403 | La sesión no tiene rol `admin`, o falta la autorización de supervisor |
| 404 | Recurso inexistente |
| 409 | Conflicto de estado (sin caja abierta, venta ya anulada, importación en curso, caja cerrada) |
| 422 | Número inválido, cantidad o pago inválido, esquema inválido |
| 423 | Sesión bloqueada (pantalla de bloqueo): desbloquear con `POST /api/auth/unlock` |
| 429 | Usuario bloqueado temporalmente por PIN incorrectos |

### Reglas de dominio que afectan al cliente
- **Unidades fraccionables:** `KG`, `GR`, `LT`, `ML`, `MT`, `CM`, `M2` aceptan decimales. Cualquier otra unidad (ej: `UN`) solo acepta cantidades enteras.
- **Precio de venta:** no se envía nunca. El servidor lo calcula como `current_cost × (1 + margin_percent / 100)`, redondeado a centavos.
- **Pagos:** la suma de `payments[].amount` tiene que ser **exactamente** el total de la venta. El vuelto se calcula en el frontend y no se envía.
- **Stock:** no se edita directamente. Solo cambia con ventas, anulaciones y `stock-movements`.
- **Bajas:** son lógicas (`is_active = false`). Nada se borra físicamente.

---

## 2. Autenticación — `/api/auth`

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/auth/device` | público | Indica si el navegador es un equipo autorizado |
| GET | `/api/auth/google/login` | público | Redirige al login de Google (navegación, no `fetch`) |
| GET | `/api/auth/google/callback` | público | Retorno de Google: autoriza el equipo y vuelve a `<ruta base>/` |
| GET | `/api/auth/users` | device | Lista los usuarios activos para el selector de login |
| GET | `/api/auth/users/{user_id}/avatar` | device | Imagen del avatar de un usuario |
| POST | `/api/auth/login` | device | Login con usuario + PIN |
| POST | `/api/auth/logout` | público | Cierra la sesión del usuario (el equipo sigue autorizado) |
| GET | `/api/auth/me` | sesión | Datos de la sesión, aunque esté bloqueada |
| POST | `/api/auth/me/verify-pin` | auth | Verifica el PIN actual antes de abrir «Editar mi perfil» |
| PUT | `/api/auth/me` | auth | Edita el perfil propio (nombre, bloqueo de pantalla, PIN, quitar foto) |
| POST | `/api/auth/me/avatar` | auth | Sube o reemplaza la foto propia |
| POST | `/api/auth/lock` | sesión | Bloquea la pantalla |
| POST | `/api/auth/unlock` | sesión | Desbloquea con el PIN del usuario de la sesión |

`sesión`: sesión vigente en este equipo, esté o no bloqueada.

### GET `/api/auth/device`
**200**: si está autorizado, además renueva la cookie `pos_device`.
```json
{ "authorized": true, "google_email": "dueno@gmail.com", "expires_at": "2026-12-21T09:00:00" }
```
`google_email` es la cuenta que autorizó el equipo y `expires_at`, cuándo vence (`null` si no está autorizado). Un equipo deja de estar autorizado cuando vence su plazo (`device_auth_days`), si un admin lo revoca o si la cuenta sale de `GOOGLE_ALLOWED_EMAILS`.

### GET `/api/auth/google/login`
**302** a Google, con selector de cuenta. El `redirect_uri` es `{PUBLIC_BASE_URL}/api/auth/google/callback`, que incluye la ruta base (ej: `https://<dominio>/mi-comercio/api/auth/google/callback`), y tiene que estar registrado en Google Cloud.

### GET `/api/auth/google/callback`
- **303** a `<ruta base>/` (`/` sin ruta base) con la cookie `pos_device` si la cuenta tiene el email verificado y está en `GOOGLE_ALLOWED_EMAILS`. Si el navegador ya tenía una autorización (vencida o no), la revoca: cada navegador tiene una sola. Borra la cookie `pos_session` previa.
- **303** a `<ruta base>/?device_error=<mensaje>` si la cuenta no está habilitada o falló el intercambio con Google.

### GET `/api/auth/users`
**200**
```json
[ { "id": 1, "name": "Administrador", "role": "admin", "avatar_url": "/api/auth/users/1/avatar?v=3f2a9c0e8b7d4a1f9e6c5b4a3d2e1f00" } ]
```
- `avatar_url`: ruta de la imagen, o `null` si el usuario no tiene avatar. Usarla tal cual: ya incluye la ruta base (ej: `/mi-comercio/api/auth/users/1/avatar?v=…`) y `?v=`, que cambia en cada subida.

**401**: el equipo no está autorizado.

### GET `/api/auth/users/{user_id}/avatar`
**200**: la imagen (`image/jpeg`, `image/png` o `image/webp`) con `Cache-Control: private, max-age=31536000, immutable`. Se pide a través de `avatar_url` (ej: `<img src>`), no se arma a mano.

| Código | Cuándo |
|--------|--------|
| 401 | Equipo no autorizado |
| 404 | El usuario no existe o no tiene avatar |

### POST `/api/auth/login`
**Request**
```json
{ "user_id": 1, "pin": "1234" }
```
**200**: setea la cookie `pos_session` y cierra la sesión anterior de este navegador, si había una (ej: un operador que pasa al panel de administrador).
```json
{ "user_id": 1, "user_name": "Administrador", "user_role": "admin", "idle_timeout_minutes": 20, "avatar_url": null }
```
- `idle_timeout_minutes`: minutos sin actividad tras los que el cliente bloquea la pantalla. El servidor aplica el mismo límite. `0` = bloqueo por inactividad desactivado (solo se bloquea con `POST /api/auth/lock`).
- `avatar_url`: como en `GET /api/auth/users`.

| Código | Cuándo |
|--------|--------|
| 401 | Equipo no autorizado, o usuario/PIN incorrecto (mismo mensaje para ambos) |
| 429 | Usuario bloqueado por 5 PIN incorrectos seguidos (5 minutos) |

### POST `/api/auth/logout`
**200**: revoca la sesión y borra la cookie `pos_session`.
```json
{ "detail": "Sesión cerrada." }
```

### GET `/api/auth/me`
**200**
```json
{ "user_id": 1, "user_name": "Administrador", "user_role": "admin", "idle_timeout_minutes": 20, "avatar_url": null, "locked": false }
```
- `locked: true` indica que la pantalla está bloqueada: el resto de los endpoints responde **423** hasta desbloquear.

**401**: equipo no autorizado o sin sesión vigente.

### Perfil propio
Cualquier usuario (admin u operador) edita su propio perfil. El cliente pide el PIN actual al abrir el panel (`verify-pin`) y lo reenvía como `current_pin` en cada guardado; el servidor lo verifica siempre. Los PIN incorrectos cuentan para el bloqueo por intentos, como en el login. No se puede cambiar el rol ni el estado.

Un PIN incorrecto responde **403**, no 401: un 401 significa sesión caída.

| Código | Cuándo (los tres endpoints) |
|--------|--------|
| 403 | PIN actual incorrecto |
| 423 | Pantalla bloqueada |
| 429 | Usuario bloqueado por 5 PIN incorrectos seguidos (5 minutos) |

#### POST `/api/auth/me/verify-pin`
```json
{ "pin": "1234" }
```
**204**: el PIN es correcto.

#### PUT `/api/auth/me`
Todo es opcional salvo `current_pin`; lo que no se envía no cambia.
```json
{ "current_pin": "1234", "name": "Ana López", "idle_timeout_minutes": 30, "new_pin": "1357", "remove_avatar": false }
```
- `idle_timeout_minutes`: de 1 a 480, o `0` para desactivar el bloqueo por inactividad. Solo el perfil propio acepta `0`; el ABM de usuarios exige de 1 a 480.
- `new_pin`: 4 dígitos. Limpia el bloqueo por intentos.
- `remove_avatar: true` quita la foto.

**200**: mismo formato que el login, con los datos nuevos.

| Código | Cuándo |
|--------|--------|
| 400 | Nombre vacío, de más de 100 caracteres o repetido entre usuarios activos; `new_pin` que no es de 4 dígitos |
| 422 | `idle_timeout_minutes` que no es 0 ni está entre 1 y 480 |

#### POST `/api/auth/me/avatar`
**Request**: `multipart/form-data` con `file` (JPG, PNG o WEBP, máx. 1 MB) y `current_pin`. Mismas reglas que `POST /api/users/{user_id}/avatar`.

**200**: mismo formato que el login, con un `avatar_url` nuevo.

| Código | Cuándo |
|--------|--------|
| 400 | Archivo vacío, de más de 1 MB o que no es JPG/PNG/WEBP |
| 422 | Falta `file` o `current_pin` |

### POST `/api/auth/lock`
**204**: bloquea la sesión. El servidor también la bloquea solo cuando pasan `idle_timeout_minutes` sin requests.

### POST `/api/auth/unlock`
**Request**
```json
{ "pin": "1234" }
```
**200**: mismo formato que el login. Solo acepta el PIN del usuario de la sesión; para entrar con otro usuario, `logout` y `login`.

| Código | Cuándo |
|--------|--------|
| 401 | PIN incorrecto, o sin sesión |
| 429 | Usuario bloqueado por intentos |

---

## 3. Configuración — `/api/settings`

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/settings` | auth | Devuelve la configuración del negocio |
| PUT | `/api/settings` | admin | Cambia `business_mode` y/o `device_auth_days` |

`business_mode` **solo cambia la interfaz**: la API se comporta igual en todos los modos.

| Modo | Uso sugerido en la UI |
|------|-----------------------|
| `SIMPLE` | Una presentación por producto, sin mostrar variantes (kiosco, almacén) |
| `VARIANTS` | Mostrar y elegir variantes: talle, color, medida (indumentaria, ferretería) |
| `WEIGHTED` | Priorizar el ingreso de peso o medida (verdulería, fiambrería) |

### GET `/api/settings`
**200**
```json
{
  "business_mode": "SIMPLE",
  "available_modes": ["SIMPLE", "VARIANTS", "WEIGHTED"],
  "device_auth_days": 7,
  "device_auth_days_range": [1, 365],
  "updated_at": "2026-12-03T10:00:00"
}
```
- `device_auth_days`: cada cuántos días un equipo autorizado tiene que volver a ingresar con Google. `device_auth_days_range` es el mínimo y el máximo aceptados.

### PUT `/api/settings`
**Request**: actualización parcial, los campos omitidos no cambian. `business_mode` no distingue mayúsculas de minúsculas.
```json
{ "business_mode": "WEIGHTED", "device_auth_days": 14 }
```
- Cambiar `device_auth_days` también afecta a los equipos ya autorizados: su vencimiento se calcula desde la fecha de autorización con el plazo vigente. Acortarlo puede dejar vencidos equipos en el momento.

**200**: mismo formato que el GET.
**422**: modo inválido o `device_auth_days` fuera de rango.

---

## 4. Punto de venta — catálogo y ventas

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/products/barcode/{barcode}` | auth | Busca la variante activa con ese código exacto |
| GET | `/api/products/search?q=` | auth | Busca variantes por código, nombre, presentación o categoría (tolerante a errores) |
| GET | `/api/products/search-barcode?q=` | auth | Busca variantes por código parcial |
| GET | `/api/payment-methods?include_inactive=false` | auth | Lista los medios de pago |
| POST | `/api/sales` | auth | Registra una venta |
| GET | `/api/sales?date=YYYY-MM-DD` | auth | Lista las ventas de un día con su detalle |

### GET `/api/products/barcode/{barcode}`
**200**: devuelve un [`VariantResponse`](#variantresponse).
**404**: no existe una variante activa con ese código.
**400**: código vacío.

### GET `/api/products/search?q={texto}`
Buscador único del POS: coincide por código de barras, nombre del producto, presentación (`label`) o nombre de la categoría. Ignora mayúsculas y acentos, y acepta palabras en cualquier orden.
- **Paso exacto:** cada palabra del texto debe estar contenida en alguno de esos campos (`"cola coca"` → Coca Cola, `"golosina"` → productos de la categoría Golosinas, `"7790"` → códigos que contienen esos dígitos).
- **Paso aproximado:** si el paso exacto no devuelve nada y el texto tiene 3 o más caracteres, compara por similitud de trigramas para tolerar errores de tipeo (`"alfajr"` → Alfajor).
- Ordena por relevancia (código exacto, luego código por prefijo, luego nombre que empieza con el texto) y devuelve como máximo 50 resultados.

**200**: `VariantResponse[]`

### GET `/api/products/search-barcode?q={dígitos}`
Busca variantes activas cuyo código de barras contiene `q`. Devuelve como máximo 50.
**200**: `VariantResponse[]`

### GET `/api/payment-methods`
| Query | Tipo | Default |
|-------|------|---------|
| `include_inactive` | bool | `false` |

**200**
```json
[
  { "id": 1, "code": "CASH", "name": "Efectivo", "is_active": true },
  { "id": 2, "code": "DEBIT", "name": "Débito", "is_active": true },
  { "id": 3, "code": "TRANSFER", "name": "Transferencia", "is_active": true }
]
```

### POST `/api/sales`
Registra la venta en **una sola transacción**: cabecera, ítems, pagos, descuento de stock y movimientos `SALE`. El servidor fija `price_at_sale` y `cost_at_sale` y asigna la venta a la caja abierta.

**Request**
```json
{
  "items": [
    { "variant_id": 1, "quantity": "0.350" },
    { "variant_id": 2, "quantity": "1" }
  ],
  "payments": [
    { "payment_method_id": 1, "amount": "7800" },
    { "payment_method_id": 4, "amount": "10000" }
  ]
}
```

| Campo | Regla |
|-------|-------|
| `items` | Al menos uno. Si una misma `variant_id` aparece en varias líneas, las cantidades se suman |
| `items[].quantity` | `> 0`. Acepta fracción solo si la unidad de la variante es fraccionable |
| `payments` | Al menos uno. No se puede repetir `payment_method_id` |
| `payments[].amount` | `> 0`. La suma tiene que ser igual al total exacto de la venta |

**201**
```json
{
  "id": "6b3f266c-fe3e-4510-81ce-15632a039ca4",
  "timestamp": "2026-12-03T22:13:37.512345",
  "total_amount": "17800.00",
  "items": [
    { "variant_id": 1, "quantity": "0.350", "price_at_sale": "8000.00", "subtotal": "2800.00" },
    { "variant_id": 2, "quantity": "1.000", "price_at_sale": "15000.00", "subtotal": "15000.00" }
  ],
  "payments": [
    { "payment_method_id": 1, "amount": "7800.00" },
    { "payment_method_id": 4, "amount": "10000.00" }
  ]
}
```

| Código | Cuándo |
|--------|--------|
| 404 | `variant_id` o `payment_method_id` inexistente |
| 409 | No hay caja abierta |
| 422 | Carrito vacío, cantidad inválida o fraccionaria en unidad discreta, stock insuficiente, variante dada de baja, medio de pago deshabilitado, medio repetido, suma de pagos distinta del total, o número mal formado |

> **Cálculo del total en el frontend:** el subtotal de cada línea es `price × quantity` redondeado a centavos (HALF_UP), y el total es la suma de esos subtotales. Para que los pagos cuadren, el frontend tiene que replicar exactamente ese redondeo.

### GET `/api/sales?date=YYYY-MM-DD`
Devuelve las ventas del día, de la más reciente a la más antigua, incluidas las anuladas.

**200**
```json
[
  {
    "id": "6b3f266c-fe3e-4510-81ce-15632a039ca4",
    "cash_close_id": 12,
    "timestamp": "2026-12-03T22:13:37.512345",
    "total_amount": "17800.00",
    "is_cancelled": false,
    "cancelled_at": null,
    "user_name": "Ana",
    "cancelled_by_name": null,
    "cancel_authorized_by_name": null,
    "payments": [
      { "payment_method_id": 1, "payment_method_name": "Efectivo", "amount": "7800.00" }
    ],
    "items": [
      {
        "variant_id": 1,
        "product_name": "Queso cremoso",
        "label": "Estándar",
        "unit": "KG",
        "quantity": "0.350",
        "price_at_sale": "8000.00",
        "subtotal": "2800.00"
      }
    ]
  }
]
```
- `cash_close_id` es la caja en la que se registró la venta. Solo se pueden anular las ventas de la caja abierta (ver `POST /api/sales/{sale_id}/cancel`).
- `user_name` es el usuario que registró la venta y `cancelled_by_name`, el que la anuló (`null` si no está anulada). `cancel_authorized_by_name` es el admin que autorizó la anulación de un operador (`null` si la anuló un admin). Los usuarios dados de baja siguen apareciendo con su nombre. En las anulaciones anteriores a la auditoría por usuario, `cancelled_by_name` es `null`.

**400**: formato de fecha inválido.

---

## 5. Caja — `/api/cash`

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/cash/state` | auth | Estado de la caja abierta |
| POST | `/api/cash/open` | auth | Abre una caja, o devuelve la que ya está abierta |
| GET | `/api/cash/profit` | auth | Rentabilidad estimada de la caja abierta |
| POST | `/api/cash/close` | auth | Cierra la caja abierta |
| POST | `/api/cash/movements` | auth | Registra un ingreso o egreso manual |
| GET | `/api/cash/movements/{cash_close_id}` | auth | Lista los movimientos manuales de una caja |
| GET | `/api/cash/history?start=&end=` | auth | Historial de cajas |

Reglas de cálculo:
- **Totales:** se calculan desde los pagos, **sin contar las ventas anuladas**.
- **Efectivo esperado:** `opening_amount + total cobrado con CASH + movements_total`. Solo el medio con código `CASH` suma al efectivo esperado. Todos los tipos de movimiento cuentan para el efectivo esperado.
- **Ganancia bruta:** `total ventas − total_cost_estimate` (costo con `cost_at_sale`).
- **Gastos (`expenses_total`):** suma, en valor absoluto, de los movimientos de tipo `EXPENSE`. Se informa como monto positivo.
- **Ganancia neta:** `gross_profit − expenses_total`. Los retiros (`WITHDRAWAL`) y los pagos a proveedor (`SUPPLIER_PAYMENT`) no la reducen.
- **Margen (`margin_percent`):** margen bruto **sobre la venta**: `gross_profit / total ventas × 100`. No es el mismo margen que el de las variantes, que se aplica sobre el costo.
- **Totales por medio:** `totals_by_payment_method` incluye todos los medios activos (con `"0.00"` si no tuvieron ventas) y también los inactivos que sí tuvieron ventas en la caja.

### GET `/api/cash/state`
**200**: devuelve un [`CashStateResponse`](#cashstateresponse). Si no hay caja abierta, devuelve `is_open: false`, `id: null`, `totals_by_payment_method: []` y los montos en `"0.00"`.

### POST `/api/cash/open`
Abre la caja a nombre del usuario de la sesión. Si ya hay una caja abierta, la devuelve sin cambios e ignora `opening_amount`.

**Request**
```json
{ "opening_amount": "1000.00" }
```
**200**: `CashStateResponse`.
**400**: monto negativo.

### GET `/api/cash/profit`
**200**: si no hay caja abierta, todo en cero.
```json
{
  "total_revenue": "17800.00",
  "total_cost_estimate": "9750.00",
  "gross_profit": "8050.00",
  "expenses_total": "300.00",
  "net_profit": "7750.00",
  "margin_percent": "45.22",
  "total_sales_count": 1
}
```
- `total_revenue` es la suma de `sales.total_amount`.
- `total_cost_estimate` es la suma de `cost_at_sale × quantity`.
- Ninguno de los dos cuenta las ventas anuladas.
- `expenses_total` y `net_profit` se calculan con los movimientos `EXPENSE` de la caja abierta.

### POST `/api/cash/close`
Bloquea la caja (las ventas en curso terminan antes de cerrar) y calcula la rentabilidad en el servidor.

**Request**
```json
{ "closing_amount": "8600.00" }
```
**200**
```json
{
  "id": 1,
  "closed_at": "2026-12-03T23:00:00",
  "closing_amount": "8600.00",
  "totals_by_payment_method": [
    { "code": "CASH", "name": "Efectivo", "total": "7800.00" },
    { "code": "DEBIT", "name": "Débito", "total": "10000.00" }
  ],
  "total_sales": "17800.00",
  "expected_cash": "8600.00",
  "cash_difference": "0.00",
  "total_cost_estimate": "9750.00",
  "gross_profit": "8050.00",
  "expenses_total": "300.00",
  "net_profit": "7750.00",
  "margin_percent": "45.22",
  "total_sales_count": 1
}
```
`cash_difference` es `closing_amount − expected_cash`: positivo significa sobrante y negativo, faltante.

**409**: no hay caja abierta.
**400**: monto negativo.

### POST `/api/cash/movements`
**Request**: `movement_type` es obligatorio. El monto no puede ser cero y su signo tiene que coincidir con el tipo.

| `movement_type` | Signo | Uso | ¿Reduce la ganancia? |
|-----------------|-------|-----|----------------------|
| `INCOME` | + | Ingreso de efectivo (reposición de cambio, aporte) | No |
| `EXPENSE` | − | Gasto del comercio (luz, flete, bolsas, limpieza) | **Sí** |
| `WITHDRAWAL` | − | Retiro de efectivo del dueño | No |
| `SUPPLIER_PAYMENT` | − | Pago a proveedor por mercadería (ya cuenta como costo al venderse) | No |

```json
{ "cash_close_id": 1, "movement_type": "EXPENSE", "amount": "-300.00", "description": "Flete", "supervisor": { "user_id": 1, "pin": "1234" } }
```
- `supervisor`: obligatorio para los egresos (`EXPENSE`, `WITHDRAWAL`, `SUPPLIER_PAYMENT`) si quien los registra no es admin. Ver [Autorización de supervisor](#autorización-de-supervisor).

**200**
```json
{ "id": 3, "cash_close_id": 1, "movement_type": "EXPENSE", "amount": "-300.00", "description": "Flete", "created_at": "2026-12-03T15:20:00", "user_name": "Ana", "authorized_by_name": "Administrador" }
```

| Código | Cuándo |
|--------|--------|
| 400 | Monto cero, descripción vacía o signo que no coincide con el tipo |
| 401 / 403 / 429 | Autorización de supervisor faltante o inválida (solo egresos de un operador) |
| 422 | `movement_type` ausente o inválido |
| 404 | La caja no existe |
| 409 | La caja está cerrada |

### GET `/api/cash/movements/{cash_close_id}`
**200**: lista de movimientos con el mismo formato que la respuesta del POST, ordenados por fecha ascendente. `user_name` es el usuario que registró el movimiento y `authorized_by_name`, el admin que lo autorizó (`null` si no hizo falta).

### GET `/api/cash/history?start=YYYY-MM-DD&end=YYYY-MM-DD`
Devuelve las cajas **abiertas** dentro del rango (ambos extremos incluidos), de la más reciente a la más antigua.

**200**
```json
[
  {
    "id": 1,
    "user_id": 1,
    "user_name": "Ana",
    "opened_at": "2026-12-03T08:00:00",
    "closed_at": "2026-12-03T23:00:00",
    "is_open": false,
    "opening_amount": "1000.00",
    "closing_amount": "8600.00",
    "totals_by_payment_method": [
      { "code": "CASH", "name": "Efectivo", "total": "7800.00" },
      { "code": "DEBIT", "name": "Débito", "total": "10000.00" }
    ],
    "movements_total": "-200.00",
    "total_sales": "17800.00",
    "expected_cash": "8600.00",
    "cash_difference": "0.00",
    "gross_profit": "8050.00",
    "total_cost_estimate": "9750.00",
    "expenses_total": "300.00",
    "net_profit": "7750.00",
    "margin_percent": "45.22"
  }
]
```
- `user_name` es el usuario que abrió la caja.
- Si la caja sigue abierta, `closing_amount`, `cash_difference`, `gross_profit`, `total_cost_estimate`, `net_profit` y `margin_percent` vienen en `null`. `expenses_total` siempre viene.
- `gross_profit` y `total_cost_estimate` son los valores guardados al cerrar: no cambian aunque después cambien los costos o se anule una venta.
- **400**: fecha inválida, o `start` posterior a `end`.

---

## 6. Administración — catálogo

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/products?include_inactive=false` | auth | Lista productos con sus variantes |
| GET | `/api/products/low-stock` | auth | Lista variantes activas con `stock <= min_stock` |
| GET | `/api/products/{product_id}` | auth | Devuelve un producto con todas sus variantes |
| POST | `/api/products` | admin | Da de alta un producto con sus variantes |
| PUT | `/api/products/{product_id}` | admin | Edita la ficha del producto |
| DELETE | `/api/products/{product_id}` | admin | Da de baja el producto y todas sus variantes |
| POST | `/api/products/{product_id}/variants` | admin | Agrega una variante |
| PUT | `/api/variants/{variant_id}` | admin | Edita una variante (sin stock) |
| DELETE | `/api/variants/{variant_id}` | admin | Da de baja una variante |

### GET `/api/products`
**200**: `ProductResponse[]`, ordenado por nombre.
```json
[
  {
    "id": 2,
    "name": "Remera básica",
    "category_id": null,
    "is_active": true,
    "variants": [
      {
        "id": 2, "product_id": 2, "label": "Talle M", "barcode": "300001", "unit": "UN",
        "current_cost": "8000.00", "margin_percent": "87.5000", "current_price": "15000.00",
        "stock": "5.000", "min_stock": "0.000", "is_low_stock": false, "is_active": true
      }
    ]
  }
]
```
`variants` incluye también las variantes dadas de baja (`is_active: false`).

### GET `/api/products/low-stock`
**200**: `VariantResponse[]`.

### GET `/api/products/{product_id}`
**200**: `ProductResponse`.
**404**: el producto no existe.

### POST `/api/products`
**Request**
```json
{
  "name": "Remera básica",
  "category_id": 1,
  "variants": [
    { "label": "Talle M", "barcode": "300001", "unit": "UN", "current_cost": "8000", "final_price": "15000", "initial_stock": "5" },
    { "label": "Talle L", "barcode": "300002", "unit": "UN", "current_cost": "8000", "margin_percent": "80", "min_stock": "2" }
  ]
}
```

| Campo de variante | Tipo | Default | Regla |
|-------------------|------|---------|-------|
| `current_cost` | string | (obligatorio) | `>= 0` |
| `margin_percent` | string | `"30"` | `>= 0`. Se ignora si viene `final_price` |
| `final_price` | string \| null | `null` | Si viene, el servidor calcula el margen a partir de él (4 decimales) |
| `label` | string | `"Estándar"` | Máximo 150 caracteres |
| `barcode` | string \| null | `null` | Único entre todas las variantes. Máximo 50 caracteres |
| `unit` | string | `"UN"` | Se pasa a mayúsculas. Máximo 10 caracteres |
| `min_stock` | string | `"0"` | `>= 0` |
| `initial_stock` | string | `"0"` | `>= 0`. Se registra como movimiento `RESTOCK` ("Stock inicial") |

**201**: `ProductResponse`.
**400**: nombre vacío, código de barras duplicado, categoría inexistente, o cantidad fraccionaria en una unidad discreta.

### PUT `/api/products/{product_id}`
Todos los campos son opcionales.
```json
{ "name": "Remera básica algodón", "category_id": 3, "clear_category": false }
```
`clear_category: true` deja el producto sin categoría y tiene prioridad sobre `category_id`.

**200**: `ProductResponse`.
**404**: el producto no existe.
**400**: nombre vacío o categoría inexistente.

### DELETE `/api/products/{product_id}`
Da de baja el producto y todas sus variantes (`is_active = false`).
**204** · **404**

### POST `/api/products/{product_id}/variants`
**Request**: el mismo formato que un elemento de `variants` en el alta de producto.
**201**: [`VariantAdminResponse`](#variantadminresponse).
**404**: el producto no existe.
**400**: datos inválidos o código de barras duplicado.

### PUT `/api/variants/{variant_id}`
Todos los campos son opcionales. **El stock no se edita acá**: para eso está [`stock-movements`](#7-administración--stock).
```json
{
  "label": "Talle M",
  "barcode": "300001",
  "clear_barcode": false,
  "unit": "UN",
  "current_cost": "8500",
  "margin_percent": "80",
  "final_price": null,
  "min_stock": "2",
  "is_active": true
}
```
- `clear_barcode: true` elimina el código de barras.
- `final_price` tiene prioridad sobre `margin_percent` y se calcula con el costo nuevo, si viene en el mismo request.
- Si cambia `current_cost`, el servidor registra el cambio en `price_history`.
- Cambiar a una unidad discreta es un **400** si el stock o el stock mínimo actuales son fraccionarios.

**200**: `VariantAdminResponse`.
**404**: la variante no existe.
**400**: datos inválidos o código de barras duplicado.

### DELETE `/api/variants/{variant_id}`
Da de baja la variante. Si era la última variante activa del producto, también da de baja el producto.
**204** · **404**

---

## 7. Administración — stock

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/variants/{variant_id}/stock-movements?limit=200` | auth | Historial de movimientos de stock |
| POST | `/api/variants/{variant_id}/stock-movements` | auth (`ADJUSTMENT`: admin) | Registra una reposición o un ajuste |

Tipos de movimiento:

| `movement_type` | Signo | Quién lo genera |
|-----------------|-------|-----------------|
| `SALE` | − | `POST /api/sales` |
| `SALE_CANCEL` | + | `DELETE /api/sales/{id}` |
| `RESTOCK` | + | Stock inicial, o una reposición manual |
| `ADJUSTMENT` | ± | Ajuste manual o importación de lista de precios |

### GET `/api/variants/{variant_id}/stock-movements`
| Query | Tipo | Default | Rango |
|-------|------|---------|-------|
| `limit` | int | 200 | 1–1000 |

**200**: lista de movimientos, del más reciente al más antiguo.
```json
[
  { "id": 4, "variant_id": 1, "movement_type": "SALE_CANCEL", "quantity_delta": "0.350", "note": "Anulación venta 6b3f…", "created_at": "2026-12-03T22:20:00", "user_name": "Administrador" },
  { "id": 3, "variant_id": 1, "movement_type": "ADJUSTMENT", "quantity_delta": "-0.150", "note": "merma", "created_at": "2026-12-03T22:15:00", "user_name": "Ana" }
]
```
`user_name` es el usuario que originó el movimiento (quien vendió, anuló, repuso, ajustó o importó). Es `null` en los movimientos anteriores a la auditoría por usuario.

### POST `/api/variants/{variant_id}/stock-movements`
Hay que enviar **exactamente uno** de estos dos campos: `quantity_delta` o `target_stock`.

**Reposición** (sumar 12 unidades):
```json
{ "movement_type": "RESTOCK", "quantity_delta": "12", "note": "Compra proveedor X" }
```
**Ajuste por diferencia:**
```json
{ "movement_type": "ADJUSTMENT", "quantity_delta": "-1", "note": "Rotura" }
```
**Ajuste a stock final** (inventario físico): el servidor calcula el delta.
```json
{ "movement_type": "ADJUSTMENT", "target_stock": "10", "note": "Conteo de inventario" }
```

| Regla | Error |
|-------|-------|
| `movement_type` tiene que ser `RESTOCK` o `ADJUSTMENT` | 400 |
| `RESTOCK` solo acepta un `quantity_delta` positivo | 400 |
| `target_stock` solo se acepta con `ADJUSTMENT` | 400 |
| El stock final no puede quedar negativo | 400 |
| `target_stock` igual al stock actual | 400 |
| Fracción en una unidad discreta | 400 |
| La variante no existe | 404 |
| `ADJUSTMENT` de un usuario sin rol `admin` (un operador solo puede reponer) | 403 |

**201**
```json
{ "id": 5, "variant_id": 1, "movement_type": "ADJUSTMENT", "quantity_delta": "-0.150", "note": "Conteo de inventario", "created_at": "2026-12-03T22:15:00", "user_name": "Ana" }
```

---

## 8. Administración — categorías

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/categories?include_inactive=false` | auth | Lista categorías ordenadas por nombre |
| POST | `/api/categories` | admin | Crea una categoría |
| PUT | `/api/categories/{category_id}` | admin | Renombra una categoría |
| DELETE | `/api/categories/{category_id}` | admin | Da de baja una categoría |

**Request (POST / PUT)**
```json
{ "name": "Bebidas" }
```
**Response (GET elemento / POST 201 / PUT 200)**
```json
{ "id": 2, "name": "Bebidas", "is_active": true }
```
- **400**: nombre vacío, de más de 100 caracteres o que ya usa otra categoría (sin distinguir mayúsculas).
- **POST reactiva:** si el nombre coincide con una categoría dada de baja, la reactiva (mismo `id`) y responde **201**.
- **PUT reactiva:** también deja la categoría en `is_active = true`.
- **DELETE:** responde **204**. Los productos conservan su `category_id`.

---

## 9. Administración — medios de pago

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/payment-methods` | auth | Ver [sección 4](#get-apipayment-methods) |
| POST | `/api/payment-methods` | admin | Crea un medio de pago |
| PUT | `/api/payment-methods/{id}` | admin | Renombra un medio, o lo habilita o deshabilita |

### POST `/api/payment-methods`
```json
{ "code": "qr_mp", "name": "QR Mercado Pago", "is_active": true }
```
- `code` se pasa a mayúsculas. Tiene entre 1 y 30 caracteres `[A-Z0-9_]`, es único y **no se puede modificar**.
- `CASH` está reservado para el efectivo: es el único medio que suma al efectivo esperado del arqueo.

**201**
```json
{ "id": 4, "code": "QR_MP", "name": "QR Mercado Pago", "is_active": true }
```
**400**: código inválido o duplicado, o nombre vacío.

### PUT `/api/payment-methods/{id}`
```json
{ "name": "QR", "is_active": false }
```
**200**: mismo formato que la respuesta del POST.
**404**: el medio no existe.
**400**: nombre vacío o de más de 80 caracteres.

Un medio deshabilitado no se puede usar en ventas nuevas (422), pero sigue apareciendo en el historial.

---

## 10. Administración — ventas, usuarios y equipos

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| POST | `/api/sales/{sale_id}/cancel` | auth (+ supervisor si no es admin) | Anula una venta |
| GET | `/api/users` | admin | Lista los usuarios (activos, o todos) |
| POST | `/api/users` | admin | Alta de usuario |
| PUT | `/api/users/{user_id}` | admin | Edita nombre, rol, PIN, bloqueo de pantalla o estado |
| DELETE | `/api/users/{user_id}` | admin | Baja lógica de un usuario |
| POST | `/api/users/{user_id}/avatar` | admin | Sube o reemplaza el avatar |
| DELETE | `/api/users/{user_id}/avatar` | admin | Quita el avatar |
| GET | `/api/devices` | admin | Lista los equipos autorizados |
| DELETE | `/api/devices/{device_id}` | admin | Revoca un equipo y cierra sus sesiones |

### POST `/api/sales/{sale_id}/cancel`
**Request**: `supervisor` es obligatorio si quien anula no es admin (ver [Autorización de supervisor](#autorización-de-supervisor)).
```json
{ "supervisor": { "user_id": 1, "pin": "1234" } }
```
Un admin puede enviar `{}`.

- Marca la venta como anulada (`is_cancelled = true`, `cancelled_at = ahora`) y registra quién la anuló y, si corresponde, quién la autorizó.
- Repone el stock con movimientos `SALE_CANCEL`.
- Solo se pueden anular ventas de la **caja abierta**. Así la venta deja de contar en los totales por medio de pago, el efectivo esperado y `/api/cash/profit`, y el cierre de esa caja ya no la incluye. Las cajas cerradas no cambian.
- Bloquea la caja abierta hasta terminar la anulación, para que no se cierre en medio.

| Código | Cuándo |
|--------|--------|
| 204 | Venta anulada |
| 400 | UUID inválido |
| 401 / 403 / 429 | Autorización de supervisor faltante o inválida |
| 404 | La venta no existe |
| 409 | La venta ya estaba anulada, o pertenece a una caja cerrada (o no hay caja abierta) |

### GET `/api/users`
**Query**: `include_inactive` (bool, `false` por defecto): si es `true`, incluye los dados de baja.

**200**: ordenados por nombre.
```json
[ { "id": 1, "name": "Administrador", "role": "admin", "is_active": true, "idle_timeout_minutes": 20, "avatar_url": null } ]
```
- `role`: `admin` o `operator` (empleado). El hash del PIN nunca se devuelve.
- `avatar_url`: como en `GET /api/auth/users`. El avatar no se envía en el alta ni en el `PUT`: tiene sus propios endpoints.

### POST `/api/users`
```json
{ "name": "Ana", "role": "operator", "pin": "4821", "idle_timeout_minutes": 20 }
```
- `idle_timeout_minutes` es opcional (20 por defecto), entero de 1 a 480.

**201**: mismo formato que un ítem de `GET /api/users`, con `is_active: true`.

| Código | Cuándo |
|--------|--------|
| 400 | Nombre vacío o de más de 100 caracteres, nombre repetido entre usuarios activos (sin distinguir mayúsculas), PIN que no es de exactamente 4 dígitos |
| 422 | `role` inválido o `idle_timeout_minutes` fuera de rango |

### PUT `/api/users/{user_id}`
Todos los campos son opcionales; los que no se envían no cambian.
```json
{ "name": "Ana López", "role": "admin", "pin": "1357", "idle_timeout_minutes": 30, "is_active": true }
```
- Cambiar el `pin` limpia el bloqueo por intentos fallidos del usuario.
- `is_active: true` reactiva a un usuario dado de baja (vuelve a validar que el nombre no esté repetido); `false` equivale al `DELETE`.

**200**: el usuario actualizado.

| Código | Cuándo |
|--------|--------|
| 400 | Mismas validaciones que el alta |
| 404 | El usuario no existe |
| 409 | Quitaría el rol `admin` o daría de baja al propio usuario de la sesión, o al último administrador activo |
| 422 | `role` inválido o `idle_timeout_minutes` fuera de rango |

### DELETE `/api/users/{user_id}`
**204**: baja lógica (`is_active = false`). Sus sesiones dejan de valer en el próximo request y deja de aparecer en `GET /api/auth/users`. El historial conserva su nombre.

| Código | Cuándo |
|--------|--------|
| 404 | El usuario no existe |
| 409 | Es el propio usuario de la sesión o el último administrador activo |

### POST `/api/users/{user_id}/avatar`
**Request**: `multipart/form-data` con el campo `file` (JPG, PNG o WEBP, máx. 1 MB). El formato se valida por el contenido, no por la extensión. El cliente recorta y reduce la imagen (256×256) antes de subirla.

**200**: el usuario actualizado (mismo formato que un ítem de `GET /api/users`), con un `avatar_url` nuevo. Si tenía otro avatar, el archivo anterior se borra.

| Código | Cuándo |
|--------|--------|
| 400 | Archivo vacío, de más de 1 MB o que no es JPG/PNG/WEBP |
| 404 | El usuario no existe |
| 422 | Falta el campo `file` |

### DELETE `/api/users/{user_id}/avatar`
**200**: el usuario actualizado, con `avatar_url: null`. Si no tenía avatar, no cambia nada.

| Código | Cuándo |
|--------|--------|
| 404 | El usuario no existe |

### GET `/api/devices`
Equipos vigentes (sin revocar ni vencer), el usado más recientemente primero.

**200**
```json
[
  {
    "id": 3,
    "google_email": "dueno@gmail.com",
    "label": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ... Chrome/131.0",
    "created_at": "2026-12-14T09:00:00",
    "last_seen_at": "2026-12-14T18:20:00",
    "expires_at": "2026-12-21T09:00:00",
    "is_current": true
  }
]
```
- `label` es el user-agent del navegador. `is_current` marca el equipo desde el que se consulta.
- `last_seen_at` se actualiza como mucho cada 5 minutos. `expires_at` es `created_at` + `device_auth_days`.

### DELETE `/api/devices/{device_id}`
**204**: revoca el equipo y todas sus sesiones. Ese navegador vuelve a pedir el ingreso con Google. Revocar el equipo actual cierra la propia sesión.

**404**: el equipo no existe.

---

## 11. Importación masiva — `/api/import`

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| POST | `/api/import/preview` | admin | Vista previa del archivo (columnas y primeras 100 filas) |
| POST | `/api/import` | admin | Inicia la importación en segundo plano |
| GET | `/api/import/status` | admin | Estado de la importación en curso o de la última |
| POST | `/api/import/categories` | admin | Crea o reactiva categorías desde un archivo (sincrónico) |

Formatos aceptados: `.csv` (UTF-8), `.xlsx` y `.xls`.

### POST `/api/import/preview` (multipart)
| Campo | Tipo |
|-------|------|
| `file` | archivo |

**200**
```json
{ "columns": ["EAN", "Descripcion", "Costo"], "preview": [ { "EAN": "779...", "Descripcion": "…", "Costo": "1.250,50" } ], "total_rows": 5000 }
```
- Se omiten las filas vacías y las columnas sin encabezado que no tienen datos.
**400**: extensión no soportada o archivo ilegible.

### POST `/api/import` (multipart)
| Campo | Tipo | Descripción |
|-------|------|-------------|
| `file` | archivo | Lista de precios |
| `column_mapping` | string (JSON) | `{campo_destino: columna_del_archivo}` |
| `global_margin` | string, opcional | Margen % para las filas sin `sale_price` válido |

Campos destino de `column_mapping`:

| Campo | Obligatorio | Descripción |
|-------|-------------|-------------|
| `barcode` | sí | Clave del upsert |
| `name` | sí | Nombre del producto (solo se usa en altas) |
| `net_cost` | sí | Costo. Acepta formato argentino (`1.250,50`) o inglés (`1250.50`) |
| `sale_price` | no | Precio de venta final. Si es válido y `>=` costo, el margen se deduce de él para que el precio quede exacto |
| `margin_percent` | no | Si falta y no se envía `global_margin`, se usa 30 |
| `category` | no | Nombre de la categoría. Se resuelve contra las categorías activas sin distinguir mayúsculas |
| `stock` | no | Stock **objetivo**. Si viene vacío, no se modifica |
| `min_stock` | no | Si viene vacío, no se modifica |
| `unit` | no | Unidad, solo para altas. Default `UN` |
| `label` | no | Presentación, solo para altas. Default `"Estándar"` |

Para ignorar una columna, el valor puede ser `"(sin asignar)"` o `"(ignorar)"`.

Margen de cada fila, por prioridad:
1. `sale_price` válido y `>=` costo.
2. `global_margin`.
3. `margin_percent` de la fila.
4. 30.

Si `sale_price` está mapeado pero la celda está vacía, es inválida o es menor al costo, la fila se importa con el margen de los pasos 2–4 y se registra una **advertencia**.

Comportamiento por fila:
- **Filas vacías:** se ignoran.
- **Costo vacío o `<= 0`, código o nombre vacíos:** la fila no se importa y se registra un **error**.
- **Código nuevo:** crea el producto con una variante. El stock inicial se registra como `RESTOCK`.
- **Código existente:**
  - Actualiza costo, margen, stock mínimo y categoría.
  - Si cambia el costo, registra el cambio en `price_history`.
  - Si viene `stock`, la diferencia se registra como `ADJUSTMENT` ("Importación de lista de precios").
- **Códigos repetidos en el archivo:** gana la última fila; las anteriores generan una advertencia.
- Todo el lote se confirma en una sola transacción: si falla, no se aplica nada.

**202**
```json
{ "detail": "Importación iniciada.", "filename": "lista.xlsx" }
```
**409**: ya hay una importación en curso.
**400**: archivo, `column_mapping` o `global_margin` inválidos.

### GET `/api/import/status`
**200**
```json
{
  "state": "done", "inserted": 120, "updated": 4300, "skipped": 580, "error_count": 3, "error_message": null,
  "errors": [ { "row_number": 27, "barcode": "7791813777021", "reason": "'cost_price' inválido o <= 0: '0'." } ],
  "warnings": [ { "row_number": 5, "barcode": "7790315058201", "reason": "Precio de venta (1540) menor al costo (2000): se aplicó margen 30%." } ]
}
```
- `state` puede ser `idle`, `running`, `done` o `error`.
- `errors` (filas no importadas) y `warnings` (filas importadas con aviso) traen como máximo 500 elementos cada una; `error_count` es el total real de errores.
- El estado se guarda en la memoria del proceso: con varios workers (`POS_WORKERS > 1`), cada uno ve el suyo.

### POST `/api/import/categories` (multipart)
| Campo | Tipo |
|-------|------|
| `file` | archivo `.csv`, `.xlsx` o `.xls` |

La fila 1 es el encabezado y cada fila siguiente es una categoría. Se lee la columna «Categoría» (también «Categorías», «Departamento», «Rubro» o «Nombre», sin distinguir mayúsculas ni acentos); si no hay ninguna, la primera columna. Las demás columnas y las celdas vacías se ignoran.

Por cada nombre (comparado sin mayúsculas, acentos ni espacios de los extremos):
- no existe → se crea;
- existe dada de baja → se reactiva con su nombre guardado;
- existe activa → sin cambios;
- repetido en el archivo o de más de 100 caracteres → se omite y se informa en `skipped`.

Todo se aplica en una sola transacción.

**200**
```json
{
  "column": "Categoría", "created": 5, "reactivated": 1, "unchanged": 3,
  "skipped": [ { "row_number": 9, "name": "bebidas", "reason": "Repetida en el archivo (fila 2)." } ]
}
```
**400**: formato no soportado, archivo ilegible o sin categorías (no se importa nada).

---

## 12. Tipos compartidos

### VariantResponse
Es la variante tal como la usa el POS.

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `variant_id` | int | Id que se envía en `POST /api/sales` |
| `product_id` | int | Producto padre |
| `product_name` | string | Nombre del producto |
| `display_name` | string | Nombre del producto, más `" — " + label` si la variante no es `"Estándar"` |
| `label` | string | Presentación |
| `barcode` | string \| null | |
| `unit` | string | `UN`, `KG`, `LT`, … |
| `current_price` | string | Precio de venta por unidad de medida |
| `stock` | string | 3 decimales |
| `is_low_stock` | bool | `stock <= min_stock` |
| `category_id` | int \| null | |
| `category_name` | string \| null | Nombre de la categoría |

### VariantAdminResponse
| Campo | Tipo |
|-------|------|
| `id`, `product_id` | int |
| `label`, `unit` | string |
| `barcode` | string \| null |
| `current_cost`, `current_price` | string (2 decimales) |
| `margin_percent` | string (4 decimales) |
| `stock`, `min_stock` | string (3 decimales) |
| `is_low_stock`, `is_active` | bool |

### ProductResponse
| Campo | Tipo |
|-------|------|
| `id` | int |
| `name` | string |
| `category_id` | int \| null |
| `is_active` | bool |
| `variants` | `VariantAdminResponse[]` |

### CashStateResponse
| Campo | Tipo | Descripción |
|-------|------|-------------|
| `id` | int \| null | `null` si no hay caja abierta |
| `is_open` | bool | |
| `user_id` | int \| null | Usuario que abrió la caja |
| `opened_at` | string \| null | |
| `opening_amount` | string | |
| `totals_by_payment_method` | `{code, name, total}[]` | Totales cobrados, sin ventas anuladas |
| `movements_total` | string | Suma neta de ingresos y egresos manuales |
| `total_sales` | string | Suma de todos los medios |
| `expected_cash` | string | Apertura + CASH + movimientos |

---

## 13. Flujo típico de una caja

```
GET  /api/auth/users                       → pantalla de login
POST /api/auth/login {user_id, pin}        → cookie de sesión
GET  /api/settings                         → la UI se adapta a business_mode
GET  /api/cash/state                       → ¿caja abierta?
POST /api/cash/open {opening_amount}       → si no lo estaba
GET  /api/payment-methods                  → botones de cobro

loop por cada venta:
  GET  /api/products/barcode/{code}        → lector de barras
  GET  /api/products/search?q=             → búsqueda manual (código, nombre o categoría)
  (el frontend arma el carrito y calcula el total y el vuelto)
  POST /api/sales {items, payments}        → 201 / 409 / 422

POST /api/cash/movements {movement_type}   → ingresos, gastos, retiros y pagos a proveedor
GET  /api/cash/profit                      → resumen previo al cierre (ganancia bruta y neta)
POST /api/cash/close {closing_amount}      → arqueo
POST /api/auth/logout
```

---

## 14. Reportes — `/api/reports`

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/reports/profit?start=&end=` | auth | Ganancia por día y total del período |

### GET `/api/reports/profit?start=YYYY-MM-DD&end=YYYY-MM-DD`
Agrupa la ganancia **por día calendario**, sin importar a qué caja pertenece cada venta. Una caja que cierra pasada la medianoche o varias cajas en el mismo día no alteran el resultado.

- Las ventas no anuladas se agrupan por la fecha de la venta (`sales.timestamp`).
- Los gastos (`EXPENSE`) se agrupan por la fecha del movimiento.
- `days` incluye solo los días con ventas o gastos, de más antiguo a más reciente.
- `totals` es la suma de todos los días del rango.
- Las fórmulas son las de la sección 5: `gross_profit = total_sales − total_cost`, `net_profit = gross_profit − expenses_total` y `margin_percent` es el margen bruto sobre la venta.
- A diferencia del historial de cajas, el costo sale de `sale_items.cost_at_sale` en el momento de la consulta. Si se anula una venta, deja de contar.

**200**
```json
{
  "start": "2026-12-01",
  "end": "2026-12-31",
  "days": [
    {
      "date": "2026-12-03",
      "total_sales": "17800.00",
      "total_cost": "9750.00",
      "gross_profit": "8050.00",
      "expenses_total": "300.00",
      "net_profit": "7750.00",
      "margin_percent": "45.22",
      "sales_count": 1
    }
  ],
  "totals": {
    "total_sales": "17800.00",
    "total_cost": "9750.00",
    "gross_profit": "8050.00",
    "expenses_total": "300.00",
    "net_profit": "7750.00",
    "margin_percent": "45.22",
    "sales_count": 1
  }
}
```
**400**: fecha inválida, `start` posterior a `end` o rango mayor a 366 días.
