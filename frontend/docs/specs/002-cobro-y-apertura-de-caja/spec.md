# Spec 002 — Cobro de ventas (F4) y apertura de caja

> Retroactiva: la feature ya está entregada. Fuentes: `doc/COBRO-Y-APERTURA-DE-CAJA.md` y la regla de `doc/sesion-caja-estado-abierto-cerrado.md` (eliminadas; quedan en el historial de git).

## Contexto y objetivo
El botón «Cobrar» del panel de venta no hacía nada, y para vender hace falta una caja abierta. Esta feature permite cerrar una venta desde el panel principal con un medio de pago configurable y calcula el vuelto en pantalla. También exige abrir la caja antes de vender. La caja está abierta si y solo si `cash_closes.closed_at IS NULL`. La apertura en el servidor es idempotente: si ya hay una caja abierta, la devuelve. Contrato: `backend/docs/architecture/API-CONTRACT.md` §4 (`POST /api/sales`, `GET /api/payment-methods`) y §5 (`GET /api/cash/state`, `POST /api/cash/open`).

## Usuarios / actores
- **Cajero** (cualquier rol con sesión).

## Historias de usuario
- H1: Como cajero quiero cobrar con el teclado (F4, Enter) para atender rápido.
- H2: Como cajero quiero ver el vuelto mientras escribo cuánto me entregaron, para no calcularlo a mano.
- H3: Como cajero quiero que el sistema me pida abrir la caja antes de vender, para que el arqueo cierre.
- H4: Como cajero quiero consultar precios y abrir o cerrar la caja con el teclado (F2 y F9), con teclas que el navegador no use, para no depender del mouse.
- H5: Como cajero quiero ver al pie del panel qué hace cada atajo, para no tener que memorizarlos.

## Requisitos funcionales (criterios de aceptación en EARS)

### Apertura de caja
- RF-1: CUANDO el usuario entre al panel de venta, EL SISTEMA consultará el estado de la caja.
- RF-2: SI no hay caja abierta, ENTONCES EL SISTEMA mostrará el modal «Abrir caja» con el monto inicial (por defecto `0.00`, seleccionado para pisarlo) y el foco en ese campo.
- RF-3: SI el monto inicial no es un número válido con hasta 2 decimales, ENTONCES EL SISTEMA mostrará «Monto inválido (hasta 2 decimales).» y no permitirá abrir.
- RF-4: CUANDO el usuario confirme con Enter, EL SISTEMA abrirá la caja con ese monto y cerrará el modal.
- RF-5: CUANDO el usuario cierre la apertura con la «×» o con Esc, EL SISTEMA cerrará el modal sin abrir la caja.
- RF-6: MIENTRAS no haya caja abierta, EL SISTEMA reemplazará «[F9] Cerrar caja» por «[F9] Abrir caja», que vuelve a consultar el estado y muestra la apertura si sigue cerrada.
- RF-7: MIENTRAS no haya caja abierta, EL SISTEMA ignorará los atajos F2 y F4 del panel de venta. F9 sigue activo como «Abrir caja» (RF-27).
- RF-8: EL SISTEMA volverá a pedir la apertura al volver al panel de venta o al intentar cobrar sin caja (409).
- RF-9: SI no se puede consultar el estado de la caja, ENTONCES EL SISTEMA mostrará un aviso que no se puede cerrar, con el botón «Reintentar».
- RF-10: EL SISTEMA mostrará en el header «Caja abierta · desde HH:MM», «Caja cerrada» o «Caja: —» mientras no conozca el estado.

### Cobro
- RF-11: CUANDO el cajero pulse F4 o «Cobrar» con productos en el carrito, EL SISTEMA abrirá el modal «Confirmar venta» con el total a cobrar.
- RF-12: MIENTRAS el carrito esté vacío, EL SISTEMA deshabilitará «Cobrar» e ignorará F4.
- RF-13: EL SISTEMA cargará los medios de pago desde la API y preseleccionará Efectivo (código `CASH`), o el primero si no hay Efectivo activo.
- RF-14: MIENTRAS el modal esté abierto, EL SISTEMA cambiará el medio de pago con ↑/↓, en forma circular.
- RF-15: SI no se pueden cargar los medios de pago, ENTONCES EL SISTEMA mostrará el error con el botón «Reintentar».
- RF-16: MIENTRAS el medio sea Efectivo, EL SISTEMA mostrará el monto entregado precargado con el total y seleccionado, y calculará el vuelto (entregado − total) mientras se escribe.
- RF-17: SI en efectivo el monto entregado es inválido o menor al total, ENTONCES EL SISTEMA mostrará «Monto insuficiente» y no permitirá confirmar.
- RF-18: MIENTRAS el medio no sea Efectivo, EL SISTEMA no pedirá monto y pondrá el foco en «Confirmar venta».
- RF-19: CUANDO el cajero confirme con Enter, EL SISTEMA registrará la venta con un único pago por el total exacto. El vuelto nunca viaja al servidor.
- RF-20: CUANDO la venta se registre, EL SISTEMA vaciará el carrito, cerrará el modal, devolverá el foco al buscador y mostrará durante 5 segundos «Venta registrada · Vuelto: $X».
- RF-21: SI el servidor rechaza la venta (por ejemplo, por falta de stock), ENTONCES EL SISTEMA mostrará el motivo en el mismo modal sin tocar el carrito.
- RF-22: SI el servidor responde 409 porque no hay caja abierta, ENTONCES EL SISTEMA volverá a consultar el estado de la caja para que aparezca la apertura.
- RF-23: CUANDO el cajero pulse Esc o «Cancelar», EL SISTEMA cerrará el modal sin tocar el carrito y devolverá el foco al buscador.
- RF-24: MIENTRAS la venta se está registrando, EL SISTEMA no permitirá cerrar el modal ni confirmar dos veces.

### Atajos del panel de venta
- RF-25: CUANDO el cajero pulse F2 con la caja abierta y sin un modal abierto, EL SISTEMA abrirá «Consultar precio».
- RF-26: CUANDO el cajero pulse F9 con la caja abierta y sin un modal abierto, EL SISTEMA abrirá la confirmación de cierre de caja, igual que el botón «[F9] Cerrar caja».
- RF-27: CUANDO el cajero pulse F9 con la caja cerrada y la apertura descartada, EL SISTEMA hará lo mismo que «[F9] Abrir caja». MIENTRAS la apertura o el aviso de error de caja estén en pantalla, EL SISTEMA ignorará F9.
- RF-28: EL SISTEMA mostrará al pie del panel de venta, a todo el ancho, un aviso con cada atajo (F2, F4, F9) y una descripción de lo que hace. El texto de F9 dirá «Cerrar caja» o «Abrir caja» según el estado de la caja.
- RF-29: CUANDO el cajero pulse F2, F4 o F9 en el panel de venta, EL SISTEMA evitará la acción por defecto del navegador. F10 y F12 dejan de ser atajos del panel.

## Requisitos no funcionales
- Dinero exacto (constitución §6): total, entregado y vuelto se calculan en centavos con enteros escalados, sin `parseFloat`.
- El precio y el costo que quedan registrados los fija el servidor al vender (`price_at_sale`, `cost_at_sale`).
- Atomicidad: la venta (cabecera, ítems, pagos, stock y movimientos) se registra en una sola transacción del servidor.

## Casos límite
- Dos terminales: una abre la caja mientras la otra muestra la apertura. «Abrir caja» vuelve a consultar el estado y habilita el panel (RF-6). Abrir dos veces es idempotente en el servidor.
- Alguien cierra la caja desde otra terminal en medio del turno: el siguiente cobro recibe 409 y vuelve la apertura (RF-22).
- Monto entregado con coma o con letras: se considera inválido y aparece «Monto insuficiente» (RF-17).
- No hay ningún medio de pago con código `CASH` activo: se preselecciona el primero (RF-13).
- F9 mientras la apertura está en pantalla: no hace nada, para no duplicar la consulta del estado (RF-27).
- F4 con el carrito vacío: no hace nada (RF-12).

## Fuera de alcance
- **Pagos mixtos** (varios medios en una misma venta): quedan pendientes y necesitan su propia spec, con entrevista, porque cambian el modal y la validación de `payments[]`.
- Cierre de caja y arqueo (`CloseCashModal`): entregado, pero sin documento de origen. Queda para una spec propia.

## Criterios de finalización
- [x] `npm run build` pasa.
- [ ] Sin caja abierta, al entrar aparece la apertura. Con la caja abierta, el header muestra la hora de apertura.
- [ ] F4 con el carrito vacío no hace nada. Con productos, abre el cobro con Efectivo y el total precargado.
- [ ] Un monto menor al total muestra «Monto insuficiente». Uno mayor muestra el vuelto, y al confirmar aparece el aviso con el vuelto.
- [ ] Una venta rechazada por stock muestra el motivo sin vaciar el carrito.
- [ ] Con la caja cerrada desde otra terminal, cobrar vuelve a pedir la apertura.
- [ ] F2 abre «Consultar precio» y F9 abre el cierre de caja. Con la apertura descartada, F9 la vuelve a mostrar.
- [ ] El aviso de atajos aparece al pie del panel y su texto de F9 cambia con el estado de la caja.

## Dudas abiertas
- Ninguna.
