# Categorías en el panel de administrador

El panel de administrador tiene una sección nueva, «Categorías», en el menú lateral. Desde ahí se crean, renombran, dan de baja e importan categorías desde Excel, sin pasar por el formulario de producto.

## Cambios realizados
Para crear una categoría se escribe el nombre y se pulsa Enter. Para renombrarla se edita en la misma fila: Enter guarda y Esc cancela. Al darla de baja se pide confirmación. La baja es lógica: los productos conservan la categoría, pero ya no aparece en el selector ni en el inventario. Cada categoría muestra cuántos productos activos la usan. Solo el rol admin puede hacer cambios.

El botón «Importar desde Excel» abre una guía con una hoja de ejemplo: encabezado «Categoría» en la fila 1 y un nombre por fila. También acepta las columnas «Departamento», «Rubro» o «Nombre»; si no encuentra ninguna, usa la primera. Por eso sirve también la planilla de productos. Se puede descargar una planilla modelo. Acepta XLSX, XLS o CSV.

Las dos vías comparan los nombres sin tener en cuenta mayúsculas ni acentos. Si la categoría no existe, se crea. Si estaba dada de baja, se reactiva. Si ya existe activa, no se duplica: al crearla a mano se muestra un error claro, que antes era un error de servidor, y al importar se cuenta como existente. En la importación, los nombres repetidos dentro del archivo o de más de 100 caracteres se omiten y se informa la fila y el motivo. Todo se guarda junto: si algo falla, no se cambia nada.

## Archivos afectados
En el backend, `routers/import_.py` suma el endpoint `POST /api/import/categories` y `application/use_cases/import_categories.py` contiene la lógica de la importación. `routers/admin.py` reactiva una categoría dada de baja al crearla y `mariadb_category_repository.py` convierte el nombre duplicado en un error 400. En el frontend, la sección vive en `features/catalog/components/CategoriesView.tsx`, con `CategoryImportModal.tsx` para la importación, y la hoja de ejemplo pasó a `shared/components/SpreadsheetSample.tsx`, que comparte con la guía de Importar lista. La planilla modelo es `public/plantilla-categorias.xlsx`. El contrato está actualizado en `doc/architecture/API-CONTRACT.md` (secciones 8 y 11).
