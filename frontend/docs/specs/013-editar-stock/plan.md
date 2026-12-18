# Plan 013 — Editar el stock desde «Editar producto»

> Spec: `spec.md`. Solo frontend: el endpoint ya existe.

## Contrato consumido
`backend/docs/architecture/API-CONTRACT.md` §7.

| Método | Ruta | Uso | RF |
|---|---|---|---|
| POST | `/api/variants/{variant_id}/stock-movements` | `{ "movement_type": "ADJUSTMENT", "target_stock" }` → 201. Solo admin (403). 400 si el stock queda negativo, si es igual al actual o si tiene fracción en una unidad discreta | RF-2, RF-5 |

## Frontend

| Archivo | Responsabilidad | RF |
|---|---|---|
| `features/catalog/types.ts` | `StockAdjustmentRequest`. La respuesta no se usa | RF-2 |
| `features/catalog/services/catalogAdminService.ts` | `adjustStock(variantId, targetStock)` | RF-2 |
| `features/catalog/lib/productForm.ts` | Campo `stock` en `VariantDraft`, que arranca con el stock actual. Lo valida `validateQuantity` en las variantes existentes. `toStockAdjustment(v)` devuelve el stock final normalizado, o `null` si no cambió | RF-1, RF-3, RF-4 |
| `features/catalog/hooks/useInventory.ts` | `updateExisting`: los ajustes van después de los `PUT` de variantes y antes de las altas y bajas. Si algo falla, `saveProduct` igual recarga | RF-2, RF-5 |
| `features/catalog/components/ProductFormModal.tsx` | La columna «Stock» pasa a ser un input en las variantes existentes. Las nuevas siguen con «Stock inicial» | RF-1, RF-6 |

## Decisiones

| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| Editar en el modal de producto | Un modal aparte «Ajustar stock» | Pedido del usuario: un solo lugar para editar la variante |
| `target_stock` | `quantity_delta` calculado en el cliente | El servidor calcula el delta con el stock vigente |
| Sin nota | Nota fija o motivo opcional | Pedido del usuario. `note` es opcional en el contrato |
| Comparar contra el stock con el que se abrió el modal | Releer el stock antes de guardar | Si no se tocó el campo, no se pisa una venta concurrente |

## Verificación (recorrido manual)

| RF | Pasos |
|---|---|
| RF-1, RF-2 | Como admin: Inventario → Editar un producto, cambiar el stock de una variante y guardar. La tabla muestra el stock nuevo y `GET /api/variants/{id}/stock-movements` tiene un `ADJUSTMENT` sin nota |
| RF-3 | Editar solo el nombre y guardar: no aparece ningún movimiento nuevo |
| RF-4 | En una variante `UN`, cargar vacío, `-1`, `abc` o `1,5`: el modal muestra el error y no se envía nada. En una variante `KG`, `2,350` se acepta |
| RF-5 | Con la API devolviendo error (por ejemplo, otra pestaña dejó el stock en el mismo valor): se muestra el `detail` y la lista se recarga |
| RF-6 | «+ Agregar variante» en edición: la variante nueva usa «Stock inicial» y se crea con ese stock |
| — | Como operador: Inventario sigue en solo lectura |
