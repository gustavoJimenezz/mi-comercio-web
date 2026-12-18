# Spec 013 — Editar el stock desde «Editar producto»

## Contexto y objetivo
En Admin › Inventario, el modal «Editar producto» muestra el stock de cada variante, pero no deja cambiarlo. El stock solo se mueve con ventas, anulaciones, reposiciones y la importación de listas. Cuando el conteo físico no coincide con el sistema (roturas, mermas, errores de carga), el admin no tiene cómo corregirlo desde la pantalla. El backend ya permite fijar el stock final con un movimiento `ADJUSTMENT` y `target_stock` (`backend/docs/architecture/API-CONTRACT.md` §7), así que el cambio es solo de frontend.

## Usuarios / actores
- Admin: edita el stock.
- Operador: no participa. Inventario sigue en solo lectura para él (spec 009).

## Historias de usuario
- H1: Como admin quiero corregir el stock de una variante desde el modal de edición del producto para que el sistema refleje lo que hay en el local.

## Requisitos funcionales (criterios de aceptación en EARS)
- RF-1: MIENTRAS se edita un producto existente, EL SISTEMA muestra el stock de cada variante activa como un campo editable que arranca con el stock actual, sin ceros decimales sobrantes (`"1.000"` → `1`, `"0.350"` → `0.35`). El stock mínimo se muestra igual.
- RF-2: CUANDO el admin guarda y el stock de una variante existente es distinto del original, EL SISTEMA envía `POST /api/variants/{id}/stock-movements` con `{ "movement_type": "ADJUSTMENT", "target_stock": "<3 decimales>" }`, sin nota.
- RF-3: SI el stock de una variante no cambió, ENTONCES EL SISTEMA no envía ningún movimiento de stock para ella.
- RF-4: SI el stock cargado está vacío, no es un número, es negativo, tiene más de 3 decimales o tiene decimales en una unidad discreta, ENTONCES EL SISTEMA muestra el error en el modal y no envía nada.
- RF-5: SI el backend rechaza el ajuste (400 o 403), ENTONCES EL SISTEMA muestra su `detail` en el modal y recarga la lista para mostrar lo que sí se guardó.
- RF-6: EL SISTEMA mantiene el campo «Stock inicial» en las variantes nuevas, sin cambios.

## Requisitos no funcionales
- Cantidades como `string` y con enteros escalados (constitución §6). Se acepta la coma decimal, igual que en los demás campos del modal.
- Ocultar la edición al operador es solo presentación: el servidor responde 403 a un `ADJUSTMENT` que no viene de un admin (constitución §8).

## Casos límite
- Si hubo una venta mientras el modal estaba abierto, el stock final queda en el valor que cargó el admin, porque `target_stock` es absoluto. Si el admin no tocó el campo, no se envía nada y la venta se conserva.
- Si justo el stock del servidor ya es igual al valor cargado, el backend responde 400 (`target_stock` igual al stock actual). Se muestra el error y la lista se recarga.
- El guardado no es atómico, igual que hoy: si falla el ajuste, los cambios anteriores (ficha y variantes) ya quedaron guardados.
- Si se cambia la unidad y el stock a la vez, el ajuste se envía después del `PUT` de la variante. Así el servidor valida la fracción contra la unidad nueva.

## Fuera de alcance
- Motivo o nota del ajuste.
- Historial de movimientos de stock.
- Ajustes por diferencia (`quantity_delta`).
- Cambios en «Reponer stock».

## Criterios de finalización
`npm run typecheck` y `npm run build` en verde, más el recorrido manual RF por RF de `plan.md`.

## Dudas abiertas
Ninguna.
