# Plan 003 — Ganancia diaria y tipos de movimiento de caja

> El backend describe lo implementado. El frontend («Ganancia por día») es una propuesta lista para implementar. Spec: `spec.md`.

## Contrato consumido
`backend/docs/architecture/API-CONTRACT.md` §5 y «Reportes».

| Método | Ruta | Uso | RF |
|---|---|---|---|
| POST | `/api/cash/movements` | `{ cash_close_id, movement_type, amount, description, supervisor? }` | RF-1–RF-4 |
| GET | `/api/cash/state` / `GET /api/cash/profit` | Efectivo esperado y rentabilidad de la caja abierta | RF-5–RF-7 |
| GET | `/api/reports/profit?start=&end=` | Ganancia por día y totales | RF-8, RF-9, RF-10–RF-13 |

## Backend (entregado)

| Capa | Archivo | Responsabilidad | RF |
|---|---|---|---|
| Dominio | `domain/models/cash_movement.py` | Tipos de movimiento y validación del signo | RF-1, RF-2 |
| Dominio | `domain/models/profit.py` (nuevo) | Ganancia bruta, neta y margen | RF-6 |
| Puertos | `domain/ports/cash_repository.py` | Gastos por caja y ganancia por día | RF-7, RF-8 |
| Aplicación | `application/use_cases/add_cash_movement.py`, `close_cash_close.py` | Tipo de movimiento y ganancia neta en el cierre | RF-1–RF-7 |
| Aplicación | `application/use_cases/get_profit_report.py` (nuevo) | Reporte por día, con un rango máximo de 366 días | RF-8, RF-9 |
| Persistencia | `infrastructure/persistence/tables.py`, `mariadb_cash_repository.py` | Columna `movement_type`, gastos y ganancia por día | RF-7, RF-8 |
| Web | `routers/cash.py`, `routers/reports.py` (nuevo), `app.py` | Exponen los datos y registran el router nuevo | RF-1–RF-9 |

Test: `tests/unit/domain/test_cash_profit.py`.

## Frontend (entregado)
- `features/cash/types.ts`: `CashMovementType` y `CashMovement`.
- `features/cash/components/CloseCashModal.tsx`: muestra ganancia bruta, gastos y ganancia neta del servidor (RF-7).
- `features/cash/components/CashCloseDetail.tsx`: lista los movimientos con su tipo (spec 004).

## Frontend (propuesta, pendiente)

| Archivo | Responsabilidad | RF |
|---|---|---|
| `features/reports/` (feature nuevo) | `services/reportsService.ts`, `hooks/useProfitReport.ts`, `components/ProfitReportView.tsx`, `types.ts` | RF-10–RF-13 |
| `features/admin/components/AdminPanel.tsx` | Suma «Ganancia por día» a `NAV_ITEMS`, sin `adminOnly`: la ven admins y operadores. `GET /api/reports/profit` ya acepta cualquier sesión (`auth`) | RF-10, RF-14 |

## Decisiones

| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| El monto lleva signo según el tipo | Monto siempre positivo con el tipo como única referencia | Ya era el formato existente: `movements_total` suma directo en el arqueo |
| Solo `EXPENSE` reduce la ganancia | Todos los egresos la reducen | El retiro no es una pérdida, y el pago a proveedor ya entra como costo al vender |
| Reporte por día calendario | Por caja | Las cajas que cierran pasada la medianoche o varias cajas en el mismo día distorsionarían el resultado |
| Feature nuevo `reports/` | Ponerlo en `cash/` | El reporte agrupa ventas de varias cajas: es otra frontera de dominio |

## Verificación (recorrido manual, cuando se implemente)

| RF | Pasos |
|---|---|
| RF-10–RF-12 | Abrir «Ganancia por día»: el mes en curso, y los totales iguales a los del servidor |
| RF-13 | Pedir un rango de más de 366 días: aparece el mensaje |
