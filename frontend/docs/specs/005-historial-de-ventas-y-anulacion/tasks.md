# Tareas 005 — Historial de ventas y anulación

> Retroactivas: documentan lo ya entregado. Completas.

- [x] T1 — Backend: anulación solo en la caja abierta, con la caja bloqueada mientras se anula, reposición de stock y `cash_close_id` en cada venta (RF-7, RF-9–RF-11, RF-13) · Hecho cuando: anular una venta de una caja cerrada se rechaza y una de la caja abierta repone el stock.
- [x] T2 — Historial: servicio, `useSalesHistory`, `SalesHistoryView` y registro de la sección en el panel (RF-1–RF-7) · Hecho cuando: la sección lista las ventas de hoy y las anuladas aparecen tachadas.
- [x] T3 — Anulación: `CancelSaleModal` con autorización de supervisor y nueva consulta del estado al abrir `CloseCashModal` (RF-8–RF-12, RF-14) · Hecho cuando: un operador anula una venta con el PIN de un admin y el historial se actualiza.

Cobertura: RF-1 a RF-14 aparecen en al menos una tarea.
