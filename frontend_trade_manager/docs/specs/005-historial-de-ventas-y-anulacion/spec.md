# Spec 005 — Historial de ventas y anulación

> Retroactiva: la feature ya está entregada. Fuente: `doc/HISTORIAL-DE-VENTAS-Y-ANULACION.md` (se conserva como registro histórico). La autorización de supervisor al anular se agregó después (spec 009, `doc/plan-frontend-nuevo.md` §4).

## Contexto y objetivo
Hace falta revisar las ventas de un día con sus productos y pagos, y anular una venta mal cargada sin descuadrar las cajas ya cerradas. Esta feature suma la sección Historial de ventas al panel de administración y permite anular solo las ventas de la caja abierta, así el cierre ya no las cuenta. Incluye backend (constitución §4): la regla de la caja abierta y el campo `cash_close_id` en cada venta. Contrato: `doc/architecture/API-CONTRACT.md` §4 (`GET /api/sales?date=`) y §10 (`POST /api/sales/{id}/cancel`).

## Usuarios / actores
- **Administrador**: consulta el historial y anula ventas.
- **Operador**: consulta el historial. Para anular necesita la autorización de un administrador (admin + PIN).

## Historias de usuario
- H1: Como administrador quiero ver las ventas de un día con sus productos y pagos, para controlar lo vendido.
- H2: Como cajero quiero anular una venta mal cargada de la caja abierta, para que el stock y el cierre queden bien.
- H3: Como dueño quiero que las ventas de cajas cerradas no se puedan anular, para que su historial no cambie.

## Requisitos funcionales (criterios de aceptación en EARS)

### Consulta
- RF-1: CUANDO el usuario entre a la sección, EL SISTEMA cargará las ventas de hoy (fecha local), y permitirá elegir otra fecha.
- RF-2: EL SISTEMA mostrará un resumen con «Ventas» y «Total vendido» (ambos sin contar las anuladas) y «Anuladas».
- RF-3: EL SISTEMA listará las ventas con hora, cajero, medio de pago, productos y total.
- RF-4: CUANDO el usuario haga clic o pulse Enter sobre una venta, EL SISTEMA desplegará o plegará su detalle: productos con cantidad, precio unitario y subtotal, y los pagos (incluidos los mixtos).
- RF-5: EL SISTEMA mostrará las ventas anuladas tachadas y con la etiqueta roja «Anulada».
- RF-6: SI la consulta falla, ENTONCES EL SISTEMA mostrará el `detail` del backend o «No se pudo cargar el historial de ventas.».

### Anulación
- RF-7: EL SISTEMA mostrará «Anular venta» solo en las ventas no anuladas que pertenecen a la caja abierta (`cash_close_id` de la venta igual al de la caja abierta).
- RF-8: CUANDO el usuario pulse «Anular venta», EL SISTEMA pedirá confirmación con la hora y el total de la venta, y explicará que se repone el stock y que deja de contar en el cierre.
- RF-9: SI quien anula no es admin, ENTONCES EL SISTEMA pedirá en el mismo modal el usuario admin y su PIN (`SupervisorFields`), y no permitirá confirmar hasta completarlos.
- RF-10: CUANDO se confirme, EL SISTEMA anulará la venta, repondrá el stock con movimientos `SALE_CANCEL`, recargará el día y volverá a consultar el estado de la caja.
- RF-11: SI la venta pertenece a una caja cerrada o ya estaba anulada, ENTONCES EL SISTEMA la rechazará (409) y mostrará el mensaje en el modal.
- RF-12: SI la autorización del supervisor falla, ENTONCES EL SISTEMA mostrará el error y vaciará el PIN.
- RF-13: MIENTRAS se anula una venta, EL SISTEMA bloqueará la caja abierta para que nadie la cierre en ese momento.
- RF-14: CUANDO se abra el modal de cierre de caja, EL SISTEMA volverá a consultar el estado, para que el efectivo esperado y las ventas no incluyan anulaciones hechas desde otra terminal. Si el usuario todavía no escribió el efectivo contado, el campo toma el nuevo efectivo esperado.

## Requisitos no funcionales
- El total del resumen se suma en centavos, sin `parseFloat`.
- Las cajas cerradas no cambian: su historial queda inmutable.

## Casos límite
- Venta anulada desde otra terminal mientras el cierre está abierto en esta: al abrir el cierre se resincroniza (RF-14).
- Venta de una caja cerrada: no muestra el botón y el servidor igual rechaza con 409 (RF-7, RF-11).
- Día sin ventas: resumen en cero.
- Operador con un PIN de admin incorrecto: el error y el PIN se vacía (RF-12).

## Fuera de alcance
- Anular ventas de cajas cerradas.
- Anulación parcial (un solo ítem de una venta).

## Criterios de finalización
- [x] `poetry run pytest` pasa (`tests/unit/application/test_cancel_sale.py`).
- [x] `npm run build` pasa.
- [ ] Una venta de la caja abierta se anula, se repone el stock y el cierre ya no la cuenta.
- [ ] Una venta de una caja cerrada no muestra «Anular venta».
- [ ] Un operador necesita el PIN de un admin para anular.

## Dudas abiertas
- Ninguna.
