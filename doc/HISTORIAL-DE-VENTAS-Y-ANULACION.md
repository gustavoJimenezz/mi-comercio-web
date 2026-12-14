# Historial de ventas y anulación en el panel de administrador

El panel de administrador suma la sección Historial de ventas. Muestra las ventas de un día con los productos vendidos y permite anular las ventas de la caja abierta, de modo que el cierre ya no las cuente.

## Cambios realizados
Al entrar se cargan las ventas de hoy, y se puede elegir otra fecha. Un resumen muestra cuántas ventas hubo, el total vendido sin contar las anuladas y cuántas se anularon. Con un clic o con Enter sobre una venta se despliega su detalle: los productos con cantidad, precio unitario y subtotal, y cómo se pagó, incluidos los pagos mixtos. Las ventas anuladas aparecen tachadas y con una etiqueta roja.

El botón "Anular venta" solo aparece en las ventas de la caja abierta, y pide confirmación antes de anular. Las ventas de cajas ya cerradas no se pueden anular: así su historial no cambia y no queda descuadrado. El servidor también lo controla y rechaza esas anulaciones con un error 409, que la pantalla muestra. Mientras anula, bloquea la caja para que nadie la cierre en ese momento.

Al anular, se repone el stock y se vuelve a consultar el estado de la caja. El modal de cierre también consulta el estado al abrirse, así el efectivo esperado y las ventas ya no incluyen la venta anulada, aunque se haya anulado desde otra terminal. Si el usuario todavía no escribió el efectivo contado, ese campo toma el nuevo efectivo esperado.

Para probar con datos se agregó una migración de prueba que carga seis cajas cerradas en los días anteriores, con ventas, pagos, alguna venta anulada y movimientos de caja. No debe aplicarse en producción.

## Archivos afectados
En el backend, `application/use_cases/cancel_sale.py` verifica que la venta sea de la caja abierta. `routers/admin.py` le pasa el repositorio de caja, y `routers/pos.py` agrega a cada venta la caja a la que pertenece (`cash_close_id`). El test está en `tests/unit/application/test_cancel_sale.py`.

En el frontend, la vista está en `features/sales/components/SalesHistoryView.tsx` y la confirmación en `CancelSaleModal.tsx`. La carga y la anulación están en `features/sales/hooks/useSalesHistory.ts` y `services/salesService.ts`. `features/admin/components/AdminPanel.tsx` agrega la sección, y `features/cash/components/CloseCashModal.tsx` consulta el estado de caja al abrirse. Los formatos de fecha pasaron a `shared/lib/dates.ts` porque ahora los usan caja y ventas.

Se actualizaron `doc/architecture/API-CONTRACT.md` (campo nuevo y nuevo caso de error 409) y `doc/plan-frontend-nuevo.md` (ítem 11 hecho, falta el atajo F8).
