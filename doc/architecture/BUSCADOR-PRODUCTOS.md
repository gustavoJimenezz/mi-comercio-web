# Buscador de productos del POS

Buscador único de la pantalla de venta (F1): encuentra variantes por **código de barras**, **nombre del producto**, **presentación** (`label`) o **categoría**, tolerando errores de tipeo. Contrato en [`API-CONTRACT.md`](./API-CONTRACT.md) (`GET /api/products/search`).

## Flujo

```text
Input (ProductSearch.tsx)
  ├─ escribe ≥ 2 caracteres ──(debounce 250 ms)──► GET /api/products/search?q=
  └─ Enter
       ├─ resultados del texto actual → elige el resaltado
       ├─ solo dígitos (escáner) → GET /api/products/barcode/{code}
       │                             └─ 404 → GET /api/products/search?q=
       └─ texto → GET /api/products/search?q=   (1 resultado → se elige directo)

GET /api/products/search
  └─ MariadbVariantRepository.search_by_name
       1. Paso exacto (SQL)      → rank_candidates → hasta 50
       2. Paso aproximado (si 1 no devuelve nada y q ≥ 3 caracteres)
                                 → rank_candidates → hasta 50
```

## Backend

### Estrategia de búsqueda (`mariadb_product_repository.py`)
1. **Paso exacto:** la consulta se normaliza y se divide en palabras. Cada palabra debe estar contenida (`LIKE %palabra%`) en el nombre, la presentación, la categoría o el código. Con la collation de MariaDB no se distinguen mayúsculas ni acentos, y las palabras pueden ir en cualquier orden. Trae hasta 200 filas y las ordena por relevancia en Python.
2. **Paso aproximado:** si el paso exacto no encuentra nada y la consulta tiene 3 o más caracteres, se cargan las variantes activas en forma liviana (id, nombre, presentación, categoría y código) y se puntúan por similitud de trigramas. Después se traen completas las 50 mejores.

El índice FULLTEXT sobre `products.name` sigue en el esquema, pero este método ya no lo usa.

### Puntuación (`infrastructure/persistence/search/text_matching.py`)
Son funciones puras, sin SQLAlchemy ni dependencias externas (compatibles con CPU sin AVX2).

| Función | Responsabilidad |
|---------|-----------------|
| `normalize` / `tokenize` | Minúsculas, sin acentos, solo letras, dígitos y espacios |
| `token_similarity` | 1.0 si es prefijo, 0.9 si está contenida, si no Dice de trigramas (solo palabras de 3 o más caracteres) |
| `score_candidate` | Cada palabra de la consulta toma su mejor similitud ponderada; si alguna queda por debajo de `MATCH_THRESHOLD` (0.5), el candidato se descarta |
| `rank_candidates` | Ordena por puntaje y luego por nombre y presentación, y corta al límite |

| Peso por campo | Valor |
|----------------|-------|
| Nombre | 1.0 |
| Código de barras | 1.0 |
| Presentación | 0.9 |
| Categoría | 0.8 |

| Bonificación | Puntos |
|--------------|--------|
| Código exacto | +2.0 |
| Código que empieza con la consulta | +0.5 |
| Nombre que empieza con la consulta | +0.3 |

### Cambios de modelo y API
- `VariantView` (`domain/ports/product_repository.py`): nuevo campo `category_name: Optional[str]`. `_base_query` hace `LEFT JOIN categories`.
- `VariantResponse` (`infrastructure/web/schemas.py`): nuevo campo `category_name` (string | null).
- `GET /api/products/search`: busca por código, nombre, presentación o categoría y ordena por relevancia. `/products/barcode/{code}` y `/products/search-barcode` no cambian.

## Frontend (`frontend_trade_manager/src/`)

| Archivo | Responsabilidad |
|---------|-----------------|
| `features/sales/types.ts` | `VariantResponse` según el contrato |
| `features/sales/services/catalogService.ts` | `search(q)` y `getByBarcode(code)` sobre `httpClient` |
| `features/sales/hooks/useProductSearch.ts` | Debounce, descarte de respuestas viejas, lógica de Enter y escáner, teclado (↑/↓/Enter/Esc) |
| `features/sales/components/ProductSearch.tsx` | Input como combobox accesible con desplegable de resultados (nombre, categoría, código, stock y precio) |
| `shared/hooks/useDebounce.ts` | Hook genérico de debounce |
| `shared/lib/format.ts` | `formatMoney` y `formatQuantity` en formato es-AR, sin `parseFloat` |

- **UI no bloqueante:** cada pedido lleva un número; las respuestas que no corresponden al último pedido se descartan. El input conserva el foco, porque los ítems usan `mousedown` con `preventDefault`.
- **Selección:** `useProductSearch({ onSelect })` avisa qué variante se eligió. Mientras no exista el carrito, la elección solo se muestra debajo del input ("Seleccionado: …").

## Tests
- `tests/unit/infrastructure/test_text_matching.py`: prueba el ranking para nombres en distinto orden, errores de tipeo, acentos, categoría, código exacto y parcial, y búsquedas sin coincidencias.

## Pendientes
- Conectar `onSelect` al carrito cuando se implemente.
- El paso aproximado recorre en memoria todas las variantes activas. Con catálogos mucho mayores a 5.000 variantes conviene evaluar una caché o un índice de trigramas.
