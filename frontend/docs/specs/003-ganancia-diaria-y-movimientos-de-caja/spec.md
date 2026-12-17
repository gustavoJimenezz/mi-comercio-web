# Spec 003 — Ganancia diaria y tipos de movimiento de caja

> Retroactiva y parcial: el backend está entregado y el frontend está pendiente (ver `tasks.md`). Fuente: `doc/GANANCIA-DIARIA-Y-MOVIMIENTOS-DE-CAJA.md` (eliminada; queda en el historial de git). Los RF de frontend («Ganancia por día») salen del backlog de frontend (hoy eliminado) y del contrato.

## Contexto y objetivo
El dueño necesita saber cuánto ganó realmente, y para eso hay que separar los gastos del comercio de sus retiros y de los pagos a proveedores. Esta feature tipifica los movimientos manuales de caja (`INCOME`, `EXPENSE`, `WITHDRAWAL`, `SUPPLIER_PAYMENT`), suma la ganancia neta a la rentabilidad, al cierre y al historial, y agrega un reporte de ganancia por día calendario. Contrato: `backend/docs/architecture/API-CONTRACT.md` §5 (`POST /api/cash/movements`, `GET /api/cash/movements/{id}`) y `GET /api/reports/profit`.

## Usuarios / actores
- **Cajero** (cualquier rol con sesión): el backend le permite registrar movimientos manuales en la caja abierta. Un egreso de un operador necesita la autorización de un supervisor.
- **Administrador y operador**: los dos consultan la ganancia por día.

## Historias de usuario
- H1: Como dueño quiero ver la ganancia neta de cada día de un rango, y la del período, para saber cuánto gané de verdad.

## Requisitos funcionales (criterios de aceptación en EARS)

### Backend (entregado)
- RF-1: EL SISTEMA exigirá un `movement_type` en cada movimiento manual de caja: `INCOME` (monto positivo) o `EXPENSE`, `WITHDRAWAL` o `SUPPLIER_PAYMENT` (monto negativo).
- RF-2: SI el monto es cero, la descripción está vacía o el signo no coincide con el tipo, ENTONCES EL SISTEMA rechazará el movimiento (400).
- RF-3: SI la caja está cerrada, ENTONCES EL SISTEMA rechazará el movimiento (409).
- RF-4: SI un operador registra un egreso sin una autorización de supervisor válida, ENTONCES EL SISTEMA lo rechazará (401 / 403 / 429).
- RF-5: EL SISTEMA contará todos los tipos de movimiento en el efectivo esperado del arqueo.
- RF-6: EL SISTEMA restará de la ganancia solo los movimientos `EXPENSE`: `net_profit = gross_profit − expenses_total`. Los retiros y los pagos a proveedor no reducen la ganancia.
- RF-7: EL SISTEMA informará `expenses_total` y `net_profit` en la rentabilidad de la caja abierta, en el cierre y en el historial de cajas. En el historial, la ganancia bruta es la que se guardó al cerrar.
- RF-8: CUANDO se consulte `GET /api/reports/profit?start=&end=`, EL SISTEMA devolverá la ganancia de cada día con ventas o gastos (las ventas agrupadas por su fecha y los gastos por la fecha del movimiento, sin importar la caja) y el total del período.
- RF-9: SI el rango del reporte supera los 366 días o es inválido, ENTONCES EL SISTEMA lo rechazará con el error del backend.

### Frontend: ganancia por día (pendiente)
- RF-10: CUANDO el usuario abra «Ganancia por día», EL SISTEMA consultará el rango del mes en curso (del día 1 a hoy, en fechas locales) y mostrará una fila por día con ventas, costo, ganancia bruta, gastos, ganancia neta, margen y cantidad de ventas.
- RF-11: CUANDO el usuario elija otro rango y pulse «Consultar», EL SISTEMA volverá a consultar.
- RF-12: EL SISTEMA mostrará el total del período tal como lo devuelve el servidor, sin recalcularlo (constitución §6).
- RF-13: SI el servidor rechaza el rango, ENTONCES EL SISTEMA mostrará su mensaje.
- RF-14: EL SISTEMA mostrará «Ganancia por día» en el menú lateral del panel de administración, tanto a admins como a operadores.

## Requisitos no funcionales
- Los montos viajan como `string` y no se recalculan en el cliente (constitución §6).
- Fechas en hora local (`shared/lib/dates.ts`).

## Casos límite
- Caja que cierra pasada la medianoche: el reporte agrupa por día calendario, no por caja (RF-8).
- Venta anulada después del cierre: deja de contar en el reporte, pero no en la ganancia bruta guardada del historial (RF-7, RF-8).
- Movimiento cargado con la caja recién cerrada desde otra terminal: 409 (RF-3).
- Días sin ventas ni gastos: no aparecen en `days` (RF-8).

## Fuera de alcance
- Calendario de cajas con notas: sección propia del backlog.
- Editar o borrar movimientos ya registrados.

## Criterios de finalización
- [x] `poetry run pytest` pasa (`tests/unit/domain/test_cash_profit.py`).
- [x] El cierre de caja y el historial muestran ganancia bruta, gastos y ganancia neta.
- [ ] «Ganancia por día» muestra el mes en curso y el total del período coincide con el del servidor.
- [ ] `npm run typecheck` y `npm run build` pasan con la sección nueva.

## Dudas abiertas
- Ninguna.
