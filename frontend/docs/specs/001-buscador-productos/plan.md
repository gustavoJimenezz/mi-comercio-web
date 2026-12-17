# Plan 001 — Buscador de productos del POS

> Retroactivo: describe cómo quedó implementado. Spec: `spec.md`.

## Contrato consumido
`backend/docs/architecture/API-CONTRACT.md` §4.

| Método | Ruta | Uso | RF |
|---|---|---|---|
| GET | `/api/products/search?q=` | Búsqueda por código, nombre, presentación o categoría, ordenada por relevancia | RF-1, RF-12, RF-17–RF-19 |
| GET | `/api/products/barcode/{code}` | Código exacto (escáner). 404 si no existe | RF-10, RF-11 |

`VariantResponse` incluye `category_name` (string | null).

## Backend

| Capa | Archivo | Responsabilidad | RF |
|---|---|---|---|
| Puerto | `domain/ports/product_repository.py` | `VariantView.category_name` | RF-3 |
| Persistencia | `infrastructure/persistence/mariadb_product_repository.py` | `MariadbVariantRepository.search_by_name`: paso exacto (`LIKE %palabra%` por palabra, hasta 200 filas) y, si no hay resultados y q ≥ 3, paso aproximado sobre una carga liviana de las variantes activas. `_base_query` hace `LEFT JOIN categories` | RF-17, RF-18 |
| Búsqueda | `infrastructure/persistence/search/text_matching.py` | `normalize`, `tokenize`, `token_similarity` (prefijo 1.0, contenida 0.9 o Dice de trigramas), `score_candidate` (umbral 0.5) y `rank_candidates` (puntaje, nombre y presentación, límite 50) | RF-19 |
| Web | `infrastructure/web/schemas.py` | `VariantResponse.category_name` | RF-3 |

Test: `tests/unit/infrastructure/test_text_matching.py`. Cubre nombres en otro orden, errores de tipeo, acentos, categoría, código exacto y parcial, y búsquedas sin coincidencias.

## Frontend: `src/features/sales/` y `src/shared/`

| Archivo | Responsabilidad | RF |
|---|---|---|
| `features/sales/types.ts` | Reexporta `VariantResponse` (definido en `shared/types/variant.ts`) | — |
| `features/sales/services/catalogService.ts` | `search(q)` y `getByBarcode(code)` sobre `httpClient` | RF-1, RF-10 |
| `features/sales/hooks/useProductSearch.ts` | Debounce de 250 ms y mínimo de 2 caracteres. Contador de pedidos para descartar respuestas viejas. `submit()` maneja el Enter: resaltado, solo dígitos → código exacto → 404 → texto, y un único resultado se elige directo. Teclado ↑/↓/Enter/Esc y `reset()` tras elegir | RF-1, RF-2, RF-5, RF-7–RF-12, RF-14, RF-15 |
| `features/sales/components/ProductSearch.tsx` | Combobox accesible con desplegable. Los ítems usan `onMouseDown` con `preventDefault` para conservar el foco y `scrollIntoView` para el resaltado. `onSelect = useCartStore.addVariant` | RF-3, RF-4, RF-6, RF-13, RF-14, RF-16 |
| `features/sales/lib/searchFocus.ts` | `SEARCH_INPUT_ID` y `focusSearchInput()`: otros componentes del panel devuelven el foco al buscador | RF-14 |
| `shared/hooks/useDebounce.ts` | Debounce genérico | RF-1 |
| `shared/lib/format.ts` | `formatMoney` y `formatQuantity` en es-AR, sin `parseFloat` | RF-3 |

## Decisiones

| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| Ranking en Python con trigramas | FULLTEXT de MariaDB | FULLTEXT no tolera errores de tipeo ni busca por categoría o código. El índice queda en el esquema, sin uso |
| Dos pasos: exacto y, solo si no encuentra nada, aproximado | Siempre aproximado | El paso exacto resuelve casi todo y es más barato. El aproximado recorre todas las variantes en memoria |
| Contador de pedidos para descartar respuestas viejas | Cancelar con `AbortController` | Más simple. No bloquea el input y alcanza para que no se mezclen resultados |
| Enter con solo dígitos → código exacto primero | Siempre búsqueda por texto | El escáner tiene que agregar el producto exacto al instante, sin elegir de una lista |
| `mousedown` con `preventDefault` en los ítems | Devolver el foco después del clic | El input nunca pierde el foco, así no se pierden caracteres del escáner |

## Verificación (recorrido manual)

| RF | Pasos |
|---|---|
| RF-1–RF-4 | Escribir «a» (no busca) y después «co» (aparece el desplegable con nombre, categoría, código, stock y precio) |
| RF-8, RF-9, RF-13 | Moverse con ↑/↓ y pulsar Enter, o hacer clic: se agrega al carrito y el foco sigue en el buscador |
| RF-10, RF-11 | Escanear un código existente: se agrega directo. Tipear un número que no existe y pulsar Enter: busca por texto |
| RF-12 | Escribir un nombre único y pulsar Enter rápido: se agrega sin pasar por el desplegable |
| RF-15 | Pulsar Esc: se limpian el texto y los resultados |
| RF-17, RF-18 | Buscar «leche entera» como «entera leche», sin acentos y con un error de tipeo |
