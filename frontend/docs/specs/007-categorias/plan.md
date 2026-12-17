# Plan 007 — Categorías en el panel de administración

> Retroactivo: describe cómo quedó implementado. Spec: `spec.md`.

## Contrato consumido
`backend/docs/architecture/API-CONTRACT.md` §8 y §11.

| Método | Ruta | Uso | RF |
|---|---|---|---|
| GET | `/api/categories` | Categorías activas | RF-1 |
| POST | `/api/categories` | Alta o reactivación. 400 si ya existe activa | RF-2–RF-4 |
| PUT | `/api/categories/{id}` | Renombrar | RF-5 |
| DELETE | `/api/categories/{id}` | Baja lógica | RF-7 |
| GET | `/api/products` | Para contar los productos activos por categoría | RF-1 |
| POST | `/api/import/categories` | `multipart/form-data` → `{ created, reactivated, unchanged, skipped[] }` | RF-10–RF-14 |

## Backend

| Capa | Archivo | Responsabilidad | RF |
|---|---|---|---|
| Aplicación | `application/use_cases/import_categories.py` | Detecta la columna, normaliza (sin mayúsculas ni acentos), crea, reactiva u omite, en una transacción | RF-10–RF-13 |
| Persistencia | `infrastructure/persistence/mariadb_category_repository.py` | El nombre duplicado pasa a ser un error 400 | RF-4 |
| Web | `routers/admin.py` | Al crear, reactiva una categoría dada de baja con el mismo nombre | RF-3 |
| Web | `routers/import_.py` | `POST /api/import/categories` | RF-10–RF-14 |

## Frontend

| Archivo | Responsabilidad | RF |
|---|---|---|
| `features/catalog/components/CategoriesView.tsx` | Alta con Enter, renombrado en la fila (Enter / Esc), confirmación de baja, avisos y pie con la ayuda de teclado | RF-1–RF-8 |
| `features/catalog/components/DeleteCategoryModal.tsx` | Confirmación de baja | RF-7 |
| `features/catalog/components/CategoryImportModal.tsx` | Guía, descarga de la planilla modelo, elección del archivo y resumen con omitidas. Esc cierra | RF-9, RF-14, RF-15 |
| `features/catalog/hooks/useCategories.ts` | Carga categorías y productos en paralelo. `productCounts` cuenta los productos activos por categoría. Acciones con recarga | RF-1–RF-7 |
| `features/catalog/services/catalogAdminService.ts` | `listCategories`, `createCategory`, `updateCategory`, `deleteCategory` e `importCategories` (`postForm`) | RF-2–RF-14 |
| `shared/components/SpreadsheetSample.tsx` | Hoja de ejemplo con aspecto de Excel, compartida con la spec 008 | RF-9 |
| `public/plantilla-categorias.xlsx` | Planilla modelo | RF-9 |
| `features/admin/components/AdminPanel.tsx` | Sección «Categorías» (`adminOnly`) | — |

## Decisiones

| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| Comparar sin mayúsculas ni acentos | Comparación exacta | Evita duplicados como «Almacén» y «almacen» |
| Crear un nombre dado de baja lo reactiva | Error de duplicado | El usuario no ve las categorías dadas de baja y espera que «vuelva» |
| Columna con alias y la primera como último recurso | Exigir una columna fija | Sirve también la planilla de productos que el comercio ya tiene |
| Importación en una sola transacción | Fila por fila | O todo o nada: no quedan importaciones a medias |
| El conteo de productos se calcula en el cliente con `GET /api/products` | Un endpoint de conteo | El inventario ya trae los productos y no hizo falta tocar el contrato |

## Verificación (recorrido manual)

| RF | Pasos |
|---|---|
| RF-1–RF-4 | Crear «Bebidas» con Enter. Volver a crearla: error claro. Crear una dada de baja: se reactiva |
| RF-5, RF-6 | Renombrar en la fila: Enter guarda, Esc cancela, vacío muestra el error |
| RF-7 | Dar de baja: pide confirmación, y los productos siguen con su categoría |
| RF-9–RF-14 | Descargar la planilla modelo, agregar un nombre repetido e importarla: resumen con la fila omitida |
