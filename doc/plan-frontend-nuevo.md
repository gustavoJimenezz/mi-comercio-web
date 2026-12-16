# Plan — Frontend nuevo (React + TypeScript)

El frontend anterior está en `frontend-backup/`. Usaba el contrato viejo de la API (un solo medio de pago, cantidades enteras, sin variantes).

El frontend nuevo va en `frontend_trade_manager/` y conserva el **aspecto** y las **secciones** del backup, pero consume la API actual descrita en `doc/architecture/API-CONTRACT.md`.

## 1. Stack

- React 18 + TypeScript (`strict`) + Vite
- Zustand (estado del carrito y de la sesión)
- Vitest (tests de utilidades)
- Proxy de desarrollo: `/api` → `http://localhost:8000`

## 2. Paleta de colores

Tomada de `frontend-backup/src/index.css`. Se define con variables CSS en `:root`.

| Rol | Variable | Color |
|---|---|---|
| Fondo de la app | `--surface` | `#f9fafb` |
| Tarjetas, inputs, header | `--surface-card` / `--surface-input` | `#ffffff` |
| Hover / ítem activo | `--surface-hover` / `--primary-light` | `#eef2ff` |
| Primario (índigo) | `--primary` / `--primary-hover` | `#4f46e5` / `#4338ca` |
| Texto principal | `--text-primary` | `#374151` |
| Texto secundario | `--text-secondary` | `#6b7280` |
| Texto de ayuda | `--text-hint` | `#9ca3af` |
| Texto sobre primario | `--text-on-primary` | `#ffffff` |
| Bordes | `--border` / `--border-focus` | `#e5e7eb` / `#4f46e5` |
| Éxito (total, cobrar) | `--success` / `--success-hover` / `--success-light` | `#059669` / `#047857` / `#d1fae5` |
| Peligro (anular, cerrar caja) | `--danger` / `--danger-hover` / `--danger-light` | `#dc2626` / `#b91c1c` / `#fee2e2` |
| Advertencia (stock bajo) | `--warning` / `--warning-hover` / `--warning-amber` / `--warning-light` | `#d97706` / `#b45309` / `#ca8a04` / `#fef9c3` |
| Teal (acciones de caja) | `--teal` / `--teal-hover` | `#0f766e` / `#0d9488` |
| Botón secundario | `--btn-sec-bg` / `--btn-sec-text` / `--btn-sec-hover` | `#e2e8f0` / `#334155` / `#cbd5e1` |
| Información | `--info` / `--info-surface` / `--info-border` / `--info-text` | `#1d4ed8` / `#f0f9ff` / `#bae6fd` / `#0c4a6e` |
| Acento violeta (transferencias en el calendario) | — | `#7c3aed` |

## 3. Aspecto

- **Estilo:** claro y plano, con grises y un acento índigo.
- **Tipografía:** `"Segoe UI", "Ubuntu", system-ui, sans-serif` a 14 px. Los códigos de barras van en monospace.
- **Bordes redondeados:**
  - 6 px en botones e inputs.
  - 8 px en tarjetas.
  - 12 px en modales.
  - Forma de píldora en los badges.
- **Pantalla completa sin scroll global:** `100vh`. Cada panel tiene su propio scroll.
- **Header fijo de 48 px, sin pestañas** (`src/app/layout/AppHeader.tsx`):
  - A la izquierda, la marca `[<comercio>] SISTEMA DE VENTAS` (nombre configurable con `VITE_COMPANY_NAME`, por defecto `POS`) y el badge de estado de caja (`Caja abierta · desde HH:MM` / `Caja cerrada`), leído de `GET /api/cash/state`.
  - A la derecha, badges con el cajero, la hora y la fecha locales, y un botón engranaje que abre el menú (Caja, Administración, Salir).
- **Pantalla de venta (panel principal tras el login) en dos columnas** (`src/features/sales/`):
  - Izquierda (~70%): buscador/lector con desplegable de resultados, tabla del carrito con controles de cantidad y el historial de compras del día con acceso a "Ver historial completo (F8)".
  - Derecha (30%): resumen de compra (ítems, subtotal y **TOTAL A PAGAR en verde a 40 px**) y acciones `[F2] Consultar precio` (modal mediano con búsqueda en tiempo real y tabla de resultados; solo consulta), `[F4] Cobrar` y `[F9] Cerrar caja` / `[F9] Abrir caja`.
  - Pie (todo el ancho): aviso «Atajos de teclado» que describe F2, F4 y F9 (el texto de F9 cambia según el estado de la caja).
- **Apertura de caja** (`src/features/cash/`): tras el login se consulta `GET /api/cash/state`. Si no hay caja abierta se muestra un modal con el monto inicial, que llama a `POST /api/cash/open`. La «×» o Esc lo cierran sin abrir la caja (ej. para ir al panel de administración); la apertura se pide otra vez al volver al panel de venta, al intentar cobrar o con el botón «Abrir caja», que reemplaza a «Cerrar caja» mientras no hay caja abierta, así que no se puede vender sin caja. Mientras la caja está cerrada, los atajos del panel de venta no responden.
- **Cobro (F4)** (`CheckoutModal`): muestra el total en verde, el medio de pago (cargado de `GET /api/payment-methods`, Efectivo por defecto; ↑/↓ cambia de medio) y, en efectivo, el **monto entregado precargado con el total** y el **vuelto** (entregado − total; si es menor, "Monto insuficiente" y no se puede confirmar). Enter confirma y Esc cancela sin tocar el carrito. Se envía un único pago por el total exacto: el vuelto no viaja al servidor. Si la venta sale bien, se vacía el carrito, el foco vuelve al buscador y se muestra un aviso con el vuelto. Un 409 (sin caja abierta) vuelve a mostrar la apertura de caja. Por ahora un solo medio de pago por venta; los pagos mixtos quedan pendientes.
- **Administración:**
  - Sidebar de 200 px. El ítem activo lleva fondo índigo claro y borde izquierdo índigo.
  - Área de contenido con título y acciones arriba.
- **Modales:** centrados sobre un overlay oscuro, con título arriba y botones abajo a la derecha.
- **Pensada para teclado:**
  - Atajos F1–F12.
  - Enter y Esc en los modales.
  - Flechas en los desplegables.

## 4. Secciones

### Secciones que tenía `frontend-backup`

| # | Sección | Atajo | Archivo en el backup | Cambios en el frontend nuevo |
|---|---|---|---|---|
| 1 | Login (usuario + PIN) ✅ | — | `pages/Login.tsx` | Dos capas (`features/auth/`): si el navegador no es un equipo autorizado, `DeviceLoginView` con «Ingresar con Google» (`/api/auth/google/login`); en un equipo autorizado, usuario + PIN. `LockScreen` bloquea la pantalla tras `idle_timeout_minutes` sin actividad (`shared/hooks/useIdleTimer.ts`) o desde «Bloquear pantalla» del menú; la app queda montada debajo y se desbloquea con el PIN del mismo usuario. `httpClient.onAuthError` avisa los 401/423 al store de sesión |
| 2 | Apertura de caja (modal) ✅ | — | `App.tsx` | Modal obligatorio para vender (`features/cash/`); la «×» o Esc lo cierran sin abrir la caja |
| 3 | Venta / POS: búsqueda, carrito, ventas del día, consultar precio (F2), cerrar/abrir caja (F9) y aviso de atajos al pie | F1 | `pages/POS.tsx` | Variantes, cantidad decimal para venta por peso y vista según `business_mode` |
| 4 | Cobro y vuelto (modal) ✅ | F4 | `components/ChangeDialog.tsx` | Medios de pago desde la API (un medio por venta; pagos mixtos pendientes) |
| 5 | Movimientos de caja (ingresos y egresos) | — (atajo a definir) | `pages/CashView.tsx` | Cada movimiento lleva tipo: ingreso, gasto, retiro o pago a proveedor (`movement_type`) |
| 6 | Calendario de cajas (con notas) | — | `pages/CalendarView.tsx` | Totales por medio de pago |
| 7 | Cierre de caja / arqueo ✅ | botón en el panel de venta | `pages/CashCloseView.tsx` | Modal de confirmación con efectivo contado (`features/cash/components/CloseCashModal.tsx`). Usa `expected_cash` y `cash_difference` del servidor; muestra ganancia bruta, gastos y ganancia neta. Al aceptar, vuelve la apertura obligatoria |
| 8 | Acceso al panel de administración ✅ | — | `App.tsx` | Se entra directo desde el menú del header con la sesión actual y las secciones se filtran por rol (`features/admin/`). Admin: todas. Operador: Inventario en modo lectura (sin alta, edición ni baja), Reponer stock, Historial de caja e Historial de ventas. El submenú plegable «Gestor de datos» agrupa Inventario, Categorías, Importar lista, Usuarios y Equipos autorizados. «Ingresar como administrador» (al pie del menú, solo para operadores) abre un modal igual al login (usuarios con rol `admin` + PIN) vía `POST /api/auth/login`: la sesión pasa al admin elegido |
| 9 | Admin › Inventario (productos y categorías) ✅ | F5 | `pages/admin/InventoryView.tsx` | Producto con variantes (`features/catalog/`). Tabla agrupada por producto con filtro local; alta/edición en modal con variantes (margen 30 % por defecto; costo/margen recalculan el precio y editar el precio envía `final_price`); baja lógica con confirmación. El stock solo se muestra. El `label` se muestra como «Variante» («Estándar» por defecto; en la tabla, «—») con ayuda fija al pie del formulario y ejemplos de mercadería y textil. Las categorías se administran en su propia sección «Categorías» del sidebar (`features/catalog/components/CategoriesView.tsx`): alta (si el nombre coincide con una dada de baja, la reactiva), renombrado en la fila (Enter guarda, Esc cancela), baja lógica con confirmación, cantidad de productos activos por categoría e «Importar desde Excel» (`CategoryImportModal.tsx`, `POST /api/import/categories`): guía con hoja de ejemplo (`shared/components/SpreadsheetSample.tsx`, compartida con la guía de Importar lista), planilla modelo `public/plantilla-categorias.xlsx` y resumen de nuevas, reactivadas, existentes y omitidas. Pendiente: atajo F5 |
| 10 | Admin › Historial de caja ✅ | — | `pages/admin/CashHistoryView.tsx` | Primera sección del sidebar de administración (`features/cash/components/CashHistoryView.tsx`). Lista por rango de fechas vía `GET /api/cash/history` con resumen (ventas y ganancia neta totales). Clic/Enter en una fila abre el detalle (`CashCloseDetail.tsx`): totales por medio de pago, rentabilidad, conciliación y movimientos manuales (`GET /api/cash/movements/{id}`); Esc vuelve |
| 11 | Admin › Historial de ventas (con anulación) ✅ | F8 | `pages/admin/SalesHistoryView.tsx` | Sección del sidebar de administración (`features/sales/components/SalesHistoryView.tsx`). Ventas de un día vía `GET /api/sales?date=` (hoy por defecto), con resumen (ventas, total y anuladas). Clic/Enter en una fila despliega los productos (cantidad, P. unit., subtotal) y los pagos (pagos mixtos incluidos). «Anular venta» solo para ventas de la caja abierta (el backend responde 409 si es de una caja cerrada), con modal de confirmación; tras anular se refresca el estado de caja, y el modal de cierre también lo refresca al abrirse. Pendiente: atajo F8 |
| 12 | Admin › Editar stock | — (atajo a definir) | `pages/admin/StockEditView.tsx` | Ajuste (`ADJUSTMENT`) indicando el stock final |
| 13 | Admin › Inyectar stock ✅ | F7 | `pages/admin/StockInjectView.tsx` | Sección «Reponer stock» del sidebar de administración (`features/stock/components/RestockView.tsx`). Se escanea o tipea el código y Enter (`GET /api/products/barcode/{code}`): el producto se elige solo y el foco pasa a la cantidad, con vista previa del stock final. Enter suma con `RESTOCK` (`POST /api/variants/{id}/stock-movements`, nota «Reposición rápida») y el foco vuelve al código; Esc descarta el producto. Enteros en unidades discretas y hasta 3 decimales en fraccionables. Lista de reposiciones de la sesión en memoria. `VariantResponse` pasó a `shared/types/variant.ts`. Pendiente: atajo F7 |
| 14 | Admin › Importar lista de precios ✅ | — (atajo a definir; F9 pasó a abrir/cerrar caja) | `pages/admin/ImportView.tsx` | Sección «Importar lista» del sidebar de administración (`features/import/components/ImportView.tsx`). El paso inicial muestra una guía de formato (`FormatGuide.tsx`): hoja de ejemplo con aspecto de Excel, qué va en cada columna y qué pasa si está vacía, reglas generales y botón para descargar la planilla modelo (`public/plantilla-importacion.xlsx`); en la vista previa queda plegable («Ver formato esperado»). Se elige un CSV/XLSX/XLS y `POST /api/import/preview` devuelve columnas y filas; las columnas se asignan solas por nombre (`lib/autoMapping.ts`: «Código de Barras», «Descripción», «Precio Costo», «Precio Venta», «Existencia», «Inv. Minimo», «Departamento», etc.) y se pueden corregir. Campos: obligatorios `barcode`, `name`, `net_cost`; opcionales `sale_price`, `margin_percent`, `category`, `stock`, `min_stock`, `unit`, `label`, más un margen por defecto para filas sin precio de venta válido. Avisa qué categorías del archivo no existen (esos productos quedan sin categoría). Vista previa de 10 filas; Enter importa en segundo plano y se consulta `GET /api/import/status` cada segundo. Resultado: nuevos, actualizados, sin cambios y con error, más tablas de errores y advertencias por fila. Esc vuelve al inicio. `httpClient.postForm` para multipart |

### Secciones nuevas (las requiere la API actual)

| Sección | Endpoint principal |
|---|---|
| Admin › Medios de pago | `/api/payment-methods` |
| Admin › Configuración del negocio (`business_mode`, `device_auth_days`: cada cuántos días los equipos vuelven a ingresar con Google) | `/api/settings` |
| Admin › Stock bajo | `/api/products/low-stock` |
| Admin › Movimientos de stock por variante | `/api/variants/{id}/stock-movements` |
| Admin › Ganancia por día (rango de fechas, total del período) | `/api/reports/profit` |
| Admin › Usuarios ✅ (`features/users/`: alta, edición de nombre/rol/PIN/bloqueo de pantalla, baja lógica con confirmación y reactivación desde «Mostrar inactivos») | `/api/users` |
| Admin › Equipos autorizados ✅ (`features/auth/components/DevicesView.tsx`, con vencimiento) | `/api/devices` |
| Autorización de supervisor ✅ (`SupervisorFields` + `useSupervisorForm`, en anular venta; pendiente en egresos de caja cuando exista su formulario) | campo `supervisor` del body |

## 5. Próximos pasos

1. **Base:** crear el proyecto Vite, los estilos con esta paleta, el cliente de API y los tipos según el contrato.
2. **Sesión y layout:** login, header con menú engranaje, apertura de caja y PIN de admin.
3. **Venta y cobro.**
4. **Caja:** movimientos, cierre y calendario.
5. **Administración:** una sección por vez.
