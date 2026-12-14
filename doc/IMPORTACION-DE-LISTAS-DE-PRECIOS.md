# Importación de listas de precios en el panel de administrador

El panel de administrador suma la sección Importar lista. Permite cargar o actualizar muchos productos de una vez desde un Excel o un CSV, por ejemplo la lista de un proveedor, respetando el precio de venta que trae la planilla.

## Cambios realizados
Antes de elegir el archivo, la pantalla muestra una guía del formato. Incluye una hoja de ejemplo con aspecto de Excel, qué va en cada columna y qué pasa si está vacía, y las reglas generales. También hay un botón para descargar una planilla modelo. Las columnas esperadas son Código de Barras, Descripción, Precio Costo, Precio Venta, Existencia, Inv. Minimo, Departamento y Unidad. Solo las tres primeras son obligatorias.

Al elegir el archivo, el servidor devuelve sus columnas y primeras filas. Las columnas se asignan solas por su nombre, aunque se escriban distinto ("Costo", "Cantidad", "Categoría", "EAN"), y se pueden corregir a mano. La pantalla avisa qué departamentos no existen como categoría, porque esos productos quedarán sin categoría. Con Enter se importa en segundo plano y la pantalla consulta el avance cada segundo. Al terminar muestra cuántos productos son nuevos, cuántos se actualizaron, cuántos no cambiaron y cuántos dieron error, con el detalle por fila. Esc vuelve al inicio.

El importador ahora acepta el precio de venta. Si es válido y no es menor al costo, el margen se calcula a partir de él y el precio queda exacto al centavo. Si falta, es inválido o es menor al costo, se usa el margen por defecto (30 %, editable) y la fila se importa con una advertencia. El margen por defecto ya no pisa el de todas las filas: solo se aplica a las que no tienen un precio usable. Los códigos repetidos también generan una advertencia, porque vale la última fila.

Las filas sin código, sin nombre o con costo en cero no se importan y quedan como error. Las filas totalmente vacías y las columnas vacías sin encabezado, comunes al final de las planillas, se ignoran. Todo se aplica en una sola transacción: si algo falla, no se cambia nada.

También se corrigió un error que ya existía. Al subir un archivo con extensión no soportada, la importación quedaba marcada "en curso" para siempre y bloqueaba las siguientes.

## Archivos afectados
En el backend, `infrastructure/importers/bulk_price_importer.py` incorpora el precio de venta, las advertencias, el aviso de códigos repetidos y el salto de filas vacías. `infrastructure/web/routers/import_.py` devuelve los errores y advertencias por fila en el estado de la importación, limpia la vista previa y valida la extensión antes de empezar. El test está en `tests/unit/infrastructure/test_bulk_price_importer.py`.

En el frontend, la sección vive en `features/import/`. La pantalla está en `components/ImportView.tsx`, la guía de formato en `components/FormatGuide.tsx`, el flujo y la consulta del estado en `hooks/useImport.ts`, y las llamadas al servidor en `services/importService.ts`. El reconocimiento automático de columnas está en `lib/autoMapping.ts`. `shared/lib/httpClient.ts` suma el envío de archivos (`postForm`) y `features/admin/components/AdminPanel.tsx` agrega la sección. La planilla modelo es `frontend_trade_manager/public/plantilla-importacion.xlsx`.

Se actualizaron `doc/architecture/API-CONTRACT.md` (campo `sale_price`, prioridad del margen, errores y advertencias en el estado) y `doc/plan-frontend-nuevo.md` (ítem 14 hecho, falta el atajo F9).
