# Plan 002 — Cobro de ventas y apertura de caja

> Retroactivo: describe cómo quedó implementado. Spec: `spec.md`.

## Contrato consumido
`backend/docs/architecture/API-CONTRACT.md` §4 y §5.

| Método | Ruta | Uso | RF |
|---|---|---|---|
| GET | `/api/cash/state` | Estado de la caja (`is_open`, `opened_at`, …) | RF-1, RF-6, RF-8–RF-10, RF-22 |
| POST | `/api/cash/open` | `{ opening_amount }`. Idempotente si ya hay caja abierta | RF-4 |
| GET | `/api/payment-methods` | Medios de pago activos | RF-13, RF-15 |
| POST | `/api/sales` | `{ items: [{ variant_id, quantity }], payments: [{ payment_method_id, amount }] }`. 409 sin caja abierta | RF-19, RF-21, RF-22 |

## Backend (existente)
La venta atómica (`ProcessSale`), la caja abierta (`cash_closes.closed_at IS NULL`, `CashClose.is_open`, `MariadbCashRepository.get_open()`) y la apertura idempotente (`GetOrOpenCashClose`) ya existían. Esta feature no cambió el backend.

## Frontend

| Archivo | Responsabilidad | RF |
|---|---|---|
| `features/cash/hooks/useCashStore.ts` | Store Zustand: `status` (`unknown` / `ready` / `error`), `state`, `openPromptDismissed`, `refresh()` (limpia el descarte), `open()`, `close()` y `reset()` al hacer logout | RF-1, RF-5, RF-8 |
| `features/cash/components/CashGate.tsx` | Se monta junto al panel de venta: consulta el estado al montarse, muestra `OpenCashModal` si la caja está cerrada y no fue descartada, y un modal de error no descartable con «Reintentar» | RF-1, RF-2, RF-8, RF-9 |
| `features/cash/components/OpenCashModal.tsx` | Monto inicial validado con `parseScaled`. Enter abre. La «×» o Esc llaman a `dismissOpenPrompt` | RF-2–RF-5 |
| `features/sales/components/SaleActions.tsx` | Rótulos «[F2] Consultar precio» y «[F4] Cobrar», este último deshabilitado sin ítems. «[F9] Cerrar caja» o «[F9] Abrir caja» según `is_open`, y «Abrir caja» llama a `refresh()` | RF-6, RF-12 |
| `features/sales/components/SalesPanel.tsx` | Atajos F2 (consultar precio), F4 (cobrar) y F9 (cerrar caja, o abrir si la apertura fue descartada y `status === 'ready'`), con `preventDefault`. Se desactivan si hay un modal abierto o si `shortcutsEnabled` es falso. F2 y F4 además exigen caja abierta. Aviso de 5 s con el vuelto | RF-7, RF-11, RF-12, RF-20, RF-25–RF-27, RF-29 |
| `features/sales/components/ShortcutsHint.tsx` | Aviso al pie del panel, a todo el ancho, con cada atajo y su descripción. El texto de F9 cambia según `is_open` | RF-28 |
| `features/sales/hooks/useCheckout.ts` | Preselecciona `CASH`, `cycleMethod` circular, entregado y vuelto en centavos, `insufficient` y `canConfirm`. Envía `amount = total`, vacía el carrito si sale bien y llama a `refreshCash()` si recibe 409 | RF-13, RF-14, RF-16, RF-17, RF-19, RF-20, RF-22, RF-24 |
| `features/sales/hooks/usePaymentMethods.ts` | Carga los medios con estado y error | RF-13, RF-15 |
| `features/sales/components/CheckoutModal.tsx` | Total, `radiogroup` de medios, entregado y vuelto. Foco en el monto (efectivo) o en «Confirmar» (otros medios). ↑/↓ cambian el medio. No se cierra mientras `submitting` | RF-11, RF-14–RF-18, RF-21, RF-23, RF-24 |
| `features/sales/services/salesService.ts`, `paymentMethodsService.ts` | Llamadas HTTP | RF-13, RF-19 |
| `shared/lib/decimal.ts` | `parseScaled` y `toDecimalString` (enteros escalados) | RF-3, RF-16, RF-17 |
| `shared/components/Modal.tsx` | La prop `dismissible` permite modales que no se cierran con Esc ni con clic afuera | RF-9, RF-24 |
| `app/layout/AppHeader.tsx` | `cashLabel()`: badge con el estado de la caja | RF-10 |
| `app/App.tsx` | Monta `CashGate` junto a `SalesPanel` y hace `resetCash` al salir | RF-1, RF-8 |

## Decisiones

| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| Se envía un único pago por el total exacto y el vuelto queda solo en pantalla | Enviar lo entregado | El servidor exige `sum(payments) == total`, y el vuelto no se persiste |
| Monto entregado precargado con el total | Campo vacío | En la mayoría de las ventas se paga justo, y así alcanza con pulsar Enter |
| La apertura se puede descartar con la «×» o Esc, y se vuelve a pedir | Modal obligatorio sin salida | Permite ir al panel de administración sin abrir la caja. Igual no se puede vender: atajos inactivos y 409 |
| Si el cobro recibe 409, se resincroniza el estado de la caja | Consultar el estado periódicamente | Detecta el cierre desde otra terminal sin tráfico constante |
| Medios de pago desde la API | Medios fijos en el código | Los medios son configurables (`payment_methods`) |
| Atajos F2, F4 y F9 | F10 y F12 | En Firefox, F10 activa la barra de menú y F12 abre las herramientas de desarrollo. F2 queda junto a F1 (venta), F4 conserva la costumbre de cobro y F9 queda lejos para no abrir ni cerrar la caja sin querer. F8 sigue reservada al historial de ventas |
| F9 con la caja cerrada solo actúa si la apertura fue descartada | F9 siempre llama a `refresh()` | Mientras la apertura o el error están en pantalla, una consulta extra no aporta nada |

## Verificación (recorrido manual)

| RF | Pasos |
|---|---|
| RF-1–RF-5 | Con la caja cerrada, entrar: aparece la apertura. Escribir «abc» (inválido), pulsar Esc (se cierra), pulsar «Abrir caja» (vuelve) y abrir con Enter |
| RF-7, RF-12 | Con la caja cerrada, F2 y F4 no hacen nada. Con la caja abierta y el carrito vacío, F4 tampoco |
| RF-13–RF-18 | Abrir el cobro: Efectivo preseleccionado y el total cargado. Probar ↑/↓, un monto menor (insuficiente), uno mayor (vuelto) y Débito (sin monto) |
| RF-19, RF-20 | Confirmar con Enter: se vacía el carrito, el foco vuelve al buscador y aparece el aviso con el vuelto |
| RF-21 | Vender más que el stock disponible: el motivo aparece en el modal |
| RF-22 | Cerrar la caja desde otra terminal y cobrar: vuelve la apertura |
| RF-25, RF-26, RF-29 | Con la caja abierta: F2 abre «Consultar precio» y F9 abre el cierre de caja. F10 y F12 no hacen nada en el panel |
| RF-27 | Cerrar la apertura con Esc: F9 la vuelve a mostrar. Con la apertura en pantalla, F9 no hace nada |
| RF-28 | El aviso aparece al pie a todo el ancho. Su texto de F9 cambia entre «Cerrar caja» y «Abrir caja» |
