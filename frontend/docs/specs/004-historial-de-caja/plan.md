# Plan 004 — Historial de caja

> Retroactivo: describe cómo quedó implementado. Spec: `spec.md`.

## Contrato consumido
`backend/docs/architecture/API-CONTRACT.md` §5.

| Método | Ruta | Uso | RF |
|---|---|---|---|
| GET | `/api/cash/history?start=&end=` | Cajas abiertas en el rango, con totales, rentabilidad y conciliación | RF-1–RF-10, RF-12, RF-13 |
| GET | `/api/cash/movements/{cash_close_id}` | Movimientos manuales de una caja | RF-11, RF-15 |

## Backend
No hubo cambios: los endpoints ya existían.

## Frontend

| Archivo | Responsabilidad | RF |
|---|---|---|
| `features/admin/components/AdminPanel.tsx` | Menú lateral del panel (sidebar de 200 px, ítem activo en índigo claro) y sección activa. El Historial de caja fue la primera sección | — |
| `features/cash/components/CashHistoryView.tsx` | Rango de fechas (por defecto `monthStart()` a hoy, con `min`/`max` cruzados), columnas del listado, «Consultar», resumen y tabla. Clic o Enter sobre una fila abre `CashCloseDetail`, y al volver se conserva el estado | RF-1, RF-2, RF-4, RF-5, RF-6, RF-8, RF-9, RF-14 |
| `features/cash/components/CashCloseDetail.tsx` | Horarios, pagos por medio, rentabilidad o «Disponible al cerrar la caja.», conciliación y movimientos con `MOVEMENT_LABELS`. Esc o «← Volver al listado» vuelven | RF-10–RF-15 |
| `features/cash/hooks/useCashHistory.ts` | `useCashHistory()`: `search(start, end)` con un contador para descartar respuestas viejas. `useCashMovements(id)`: carga los movimientos de la caja con cancelación | RF-2, RF-3, RF-8, RF-11, RF-15 |
| `features/cash/services/cashService.ts` | `history(start, end)` y `movements(id)` | RF-1, RF-11 |
| `features/cash/lib/format.ts` | Formatos de fecha y color según el signo (sobrante o faltante) | RF-10 |
| `shared/lib/decimal.ts` | Suma de montos con signo en enteros escalados | RF-7 |
| `shared/lib/dates.ts` | `monthStart`, `toLocalDate`, `formatDateTime` | RF-1 |

## Decisiones

| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| Los montos calculados (esperado, diferencia, ganancias) se toman del servidor | Recalcularlos en el navegador | Constitución §6: una sola fuente de cálculo, con el mismo redondeo |
| La ganancia neta del resumen suma solo las cajas cerradas | Sumar también las abiertas | Las abiertas no tienen ganancia calculada y distorsionarían el total |
| El detalle reemplaza a la tabla dentro de la misma vista | Abrirlo en un modal | Hay más espacio para varias tablas, y Esc vuelve con el estado intacto |
| Mes en curso por defecto | Solo el día de hoy | Es la consulta más habitual para controlar el período |

## Verificación (recorrido manual)

| RF | Pasos |
|---|---|
| RF-1, RF-4, RF-6 | Entrar: se ve del día 1 a hoy. El resumen excluye la ganancia de la caja abierta |
| RF-2, RF-8 | Elegir un rango y pulsar «Consultar». Comprobar que el selector no deja poner un inicio posterior al fin. Con el backend detenido, aparece el mensaje de error |
| RF-9–RF-13 | Pulsar Enter sobre una caja cerrada: pagos, rentabilidad, conciliación y movimientos con su tipo |
| RF-12 | Abrir el detalle de la caja abierta: «Disponible al cerrar la caja.» |
| RF-14 | Pulsar Esc: vuelve al listado con las mismas fechas y resultados |
