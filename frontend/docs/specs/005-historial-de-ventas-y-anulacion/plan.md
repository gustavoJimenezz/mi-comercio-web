# Plan 005 — Historial de ventas y anulación

> Retroactivo: describe cómo quedó implementado. Spec: `spec.md`.

## Contrato consumido
`backend/docs/architecture/API-CONTRACT.md` §4 y §10.

| Método | Ruta | Uso | RF |
|---|---|---|---|
| GET | `/api/sales?date=YYYY-MM-DD` | Ventas del día con ítems, pagos, `is_cancelled` y `cash_close_id` | RF-1–RF-7 |
| POST | `/api/sales/{id}/cancel` | `{ supervisor? }` → 204. 409 si la venta es de una caja cerrada o ya estaba anulada | RF-9–RF-13 |
| GET | `/api/cash/state` | Id de la caja abierta y efectivo esperado | RF-7, RF-10, RF-14 |

## Backend

| Capa | Archivo | Responsabilidad | RF |
|---|---|---|---|
| Aplicación | `application/use_cases/cancel_sale.py` | Verifica que la venta sea de la caja abierta, bloquea la caja mientras anula y repone el stock (`SALE_CANCEL`) | RF-10, RF-11, RF-13 |
| Web | `routers/admin.py` | Pasa el repositorio de caja al caso de uso y valida el supervisor | RF-9, RF-11 |
| Web | `routers/pos.py` | Agrega `cash_close_id` a cada venta | RF-7 |

Test: `tests/unit/application/test_cancel_sale.py`.

## Frontend

| Archivo | Responsabilidad | RF |
|---|---|---|
| `features/sales/components/SalesHistoryView.tsx` | Fecha (hoy por defecto), resumen (`activeSales` excluye las anuladas), filas desplegables con clic o Enter, «Anulada» tachada, `canCancel = !is_cancelled && cash_close_id === openCashCloseId` | RF-1–RF-7 |
| `features/sales/components/CancelSaleModal.tsx` | Confirmación con hora y total, `SupervisorFields` y `useSupervisorForm`. Si falla, vacía el PIN | RF-8, RF-9, RF-11, RF-12 |
| `features/sales/hooks/useSalesHistory.ts` | Carga del día. `cancel` recarga el día y hace `refreshCash()` en paralelo | RF-1, RF-6, RF-10 |
| `features/sales/services/salesService.ts` | `list(date)` y `cancel(id, supervisor?)` | RF-1, RF-10 |
| `features/cash/components/CloseCashModal.tsx` | Hace `refresh()` al abrirse. El efectivo contado sigue al esperado mientras el usuario no lo edita | RF-14 |
| `features/admin/components/AdminPanel.tsx` | Sección «Historial de ventas» | — |
| `shared/lib/dates.ts` | Formatos de fecha compartidos por caja y ventas | RF-1 |

## Decisiones

| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| Solo se anulan ventas de la caja abierta | Anular cualquier venta | Anular en una caja cerrada descuadraría su arqueo ya guardado |
| El servidor también rechaza con 409 | Controlarlo solo en la UI | Constitución §8: el permiso real lo valida el servidor |
| Bloquear la caja mientras se anula | Sin bloqueo | Evita cerrar la caja en medio de la anulación |
| El cierre de caja resincroniza al abrirse | Consultar el estado periódicamente | Toma anulaciones hechas desde otra terminal sin tráfico constante |
| Supervisor (admin + PIN) para el operador | Prohibirle anular | El operador puede resolver una venta mal cargada con aval de un admin en el momento |

## Verificación (recorrido manual)

| RF | Pasos |
|---|---|
| RF-1–RF-5 | Entrar: ventas de hoy con resumen. Pulsar Enter sobre una venta: productos y pagos. Las anuladas aparecen tachadas |
| RF-7–RF-10 | Anular una venta de la caja abierta: se repone el stock y el resumen se actualiza |
| RF-9, RF-12 | Como operador, anular: pide admin y PIN. Con un PIN incorrecto aparece el error y el PIN se vacía |
| RF-11 | Elegir una fecha con cajas cerradas: no aparece «Anular venta» |
| RF-14 | Anular desde otra terminal y abrir el cierre: el efectivo esperado ya no la incluye |
