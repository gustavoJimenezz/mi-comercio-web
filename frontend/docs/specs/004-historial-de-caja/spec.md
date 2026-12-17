# Spec 004 — Historial de caja en el panel de administración

> Retroactiva: la feature ya está entregada. Fuente: `doc/HISTORIAL-DE-CAJA-EN-PANEL-ADMIN.md` (eliminada; queda en el historial de git).

## Contexto y objetivo
El administrador necesita revisar las cajas de un período, ver cuánto se vendió y cuánto se ganó, y abrir el detalle de cualquier caja para controlar el arqueo. Esta feature agregó el menú lateral del panel de administración y, como primera sección, el Historial de caja conectado a la API. No cambia el backend. Contrato: `backend/docs/architecture/API-CONTRACT.md` §5 (`GET /api/cash/history`, `GET /api/cash/movements/{id}`).

## Usuarios / actores
- **Administrador** y **operador**. Según la spec 009, el operador también ve esta sección.

## Historias de usuario
- H1: Como administrador quiero ver las cajas de un rango de fechas con su total vendido y su ganancia neta, para controlar el período.
- H2: Como administrador quiero abrir el detalle de una caja para revisar sus pagos, rentabilidad, conciliación y movimientos.

## Requisitos funcionales (criterios de aceptación en EARS)

### Listado
- RF-1: CUANDO el usuario entre a la sección, EL SISTEMA cargará las cajas abiertas desde el primer día del mes hasta hoy, en fechas locales.
- RF-2: CUANDO el usuario elija otro rango y pulse «Consultar», EL SISTEMA volverá a consultar y mostrará «Consultando…» mientras espera. Los campos de fecha no permiten un inicio posterior al fin.
- RF-3: CUANDO llegue la respuesta de una consulta anterior a la última, EL SISTEMA la descartará.
- RF-4: EL SISTEMA mostrará sobre la tabla un resumen con «Cajas encontradas», «Ventas totales» y «Ganancia neta total».
- RF-5: EL SISTEMA mostrará en la tabla, por caja: número, apertura, cierre, cajero, estado («Abierta» / «Cerrada»), monto inicial, total de ventas, ganancia neta, margen y diferencia.
- RF-6: EL SISTEMA sumará en la ganancia neta del resumen solo las cajas cerradas, porque las abiertas todavía no tienen ganancia calculada.
- RF-7: EL SISTEMA sumará los totales del resumen en centavos, sin `parseFloat`.
- RF-8: SI el servidor rechaza la consulta, ENTONCES EL SISTEMA mostrará su mensaje o «No se pudo cargar el historial de caja.».

### Detalle
- RF-9: CUANDO el usuario haga clic o pulse Enter sobre una fila, EL SISTEMA abrirá el detalle de esa caja.
- RF-10: EL SISTEMA mostrará en el detalle quién abrió la caja, los horarios de apertura y cierre, las ventas por medio de pago tal como las devuelve el servidor, la rentabilidad (costo, ganancia bruta, gastos, ganancia neta y margen) y la conciliación de efectivo con el sobrante o faltante.
- RF-11: EL SISTEMA listará al final del detalle los movimientos manuales de la caja (ingresos, gastos, retiros y pagos a proveedor) con hora, tipo en español, descripción, usuario (y «autorizó X» si hubo supervisor) y monto con signo.
- RF-12: MIENTRAS la caja del detalle siga abierta, EL SISTEMA mostrará la rentabilidad como «Disponible al cerrar la caja.».
- RF-13: EL SISTEMA tomará del servidor el efectivo esperado, la diferencia y las ganancias, sin recalcularlos.
- RF-14: CUANDO el usuario pulse Esc o «← Volver al listado», EL SISTEMA volverá a la tabla y conservará las fechas y los resultados.
- RF-15: SI no se pueden cargar los movimientos de la caja, ENTONCES EL SISTEMA mostrará «No se pudieron cargar los movimientos.» o el `detail` del backend.

## Requisitos no funcionales
- Dinero exacto (constitución §6): los montos calculados vienen del servidor. Solo los totales del resumen se suman en el cliente, con enteros escalados.
- Fechas en hora local (`shared/lib/dates.ts`: `monthStart`, `toLocalDate`, `formatDateTime`).

## Casos límite
- Rango sin cajas: tabla vacía y resumen en cero.
- Caja abierta dentro del rango: suma al total vendido, pero no a la ganancia neta (RF-6).
- Consultas seguidas rápidas: solo se muestra la última (RF-3).
- Caja sin movimientos manuales: la lista queda vacía.

## Fuera de alcance
- Calendario de cajas con notas: sección propia del backlog.
- Reporte de ganancia por día calendario: spec 003.
- Editar o reabrir cajas cerradas.

## Criterios de finalización
- [x] `npm run build` pasa.
- [ ] Al entrar se ve el mes en curso con el resumen. Cambiar el rango y pulsar «Consultar» actualiza la tabla.
- [ ] Enter sobre una caja cerrada muestra pagos, rentabilidad, conciliación y movimientos. Esc vuelve al listado con las fechas intactas.
- [ ] Una caja abierta muestra «Disponible al cerrar la caja.».

## Dudas abiertas
- Ninguna.
