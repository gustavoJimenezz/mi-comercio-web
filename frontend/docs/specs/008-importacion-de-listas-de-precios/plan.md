# Plan 008 — Importación de listas de precios

> Retroactivo: describe cómo quedó implementado. Spec: `spec.md`.

## Contrato consumido
`backend/docs/architecture/API-CONTRACT.md` §11.

| Método | Ruta | Uso | RF |
|---|---|---|---|
| POST | `/api/import/preview` (multipart) | Columnas y primeras filas del archivo | RF-3, RF-4 |
| POST | `/api/import` (multipart) | Inicia la importación en segundo plano con el mapeo y el margen por defecto | RF-8–RF-14 |
| GET | `/api/import/status` | Avance y resultado: nuevos, actualizados, sin cambios, errores y advertencias por fila | RF-8, RF-15 |
| GET | `/api/categories` | Para avisar qué departamentos no existen | RF-7 |

## Backend

| Capa | Archivo | Responsabilidad | RF |
|---|---|---|---|
| Importador | `infrastructure/importers/bulk_price_importer.py` | Precio de venta → margen, advertencias (precio inválido, códigos repetidos), salto de filas y columnas vacías, errores por fila, una transacción | RF-9–RF-14 |
| Web | `infrastructure/web/routers/import_.py` | Valida la extensión antes de empezar, limpia la vista previa y devuelve errores y advertencias en el estado | RF-4, RF-15 |

Test: `tests/unit/infrastructure/test_bulk_price_importer.py`.

## Frontend: `src/features/import/`

| Archivo | Responsabilidad | RF |
|---|---|---|
| `components/ImportView.tsx` | Pasos (inicio, vista previa y mapeo, importando, resultado), aviso de categorías inexistentes, Enter importa, Esc vuelve al inicio | RF-3, RF-5–RF-8, RF-15, RF-16 |
| `components/FormatGuide.tsx` | Guía de formato con `SpreadsheetSample`, columnas, reglas y descarga de la planilla modelo. Plegable en la vista previa | RF-1, RF-2 |
| `hooks/useImport.ts` | Flujo por pasos (`step`) y consulta del estado cada 1000 ms | RF-3, RF-8, RF-15 |
| `services/importService.ts` | `preview`, `start` y `status` con `httpClient.postForm` y `get` | RF-3, RF-8 |
| `lib/autoMapping.ts` | Asignación de columnas por nombre con alias | RF-5 |
| `types.ts` | Contratos de vista previa, inicio y estado | — |
| `shared/lib/httpClient.ts` | `postForm` para multipart | RF-3, RF-8 |
| `public/plantilla-importacion.xlsx` | Planilla modelo | RF-1 |
| `features/admin/components/AdminPanel.tsx` | Sección «Importar lista» (`adminOnly`) | — |

## Decisiones

| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| Importación en segundo plano con consulta del estado | Request sincrónico | Las listas grandes superan el tiempo de un request, y la UI no se bloquea |
| El precio de venta de la planilla manda si es válido | Aplicar siempre el margen por defecto | El proveedor o el comercio ya fijaron ese precio, y queda exacto al centavo |
| El margen por defecto solo para las filas sin precio usable | Pisar el margen de todas las filas | Antes pisaba todo: ahora solo completa lo que falta |
| Advertencia (no error) ante precio inválido o código repetido | Rechazar la fila | La fila igual es útil, y el usuario se entera |
| Asignación automática por alias, corregible | Exigir encabezados exactos | Cada proveedor nombra las columnas distinto |

## Verificación (recorrido manual)

| RF | Pasos |
|---|---|
| RF-1–RF-3 | Entrar: guía visible. Descargar la planilla modelo y elegirla: vista previa de 10 filas |
| RF-4 | Elegir un `.txt`: rechazado. Después, una importación válida funciona |
| RF-5–RF-7 | Renombrar «Precio Costo» a «Costo»: se asigna igual. Usar un departamento inexistente: aparece el aviso |
| RF-8–RF-15 | Importar con una fila con el precio menor al costo y otra sin código: resultado con advertencia y error |
| RF-16 | Pulsar Esc en la vista previa: vuelve al inicio |
