# Spec 008 — Importación de listas de precios

> Retroactiva: la feature ya está entregada. Fuente: `doc/IMPORTACION-DE-LISTAS-DE-PRECIOS.md` (eliminada; queda en el historial de git).

## Contexto y objetivo
El comercio recibe listas de proveedores en Excel o CSV y necesita cargar o actualizar muchos productos de una vez, respetando el precio de venta que trae la planilla. Esta feature suma la sección «Importar lista» al panel de administración. Tiene una guía de formato, reconoce las columnas solas, importa en segundo plano y muestra un resultado con los errores y advertencias por fila. Incluye backend (precio de venta, advertencias y saltos de filas vacías) y frontend (constitución §4). Contrato: `backend/docs/architecture/API-CONTRACT.md` §11.

## Usuarios / actores
- **Administrador**: la sección es solo para admin (spec 009).

## Historias de usuario
- H1: Como administrador quiero importar la lista de un proveedor sin reacomodar sus columnas.
- H2: Como administrador quiero que se respete el precio de venta de la planilla, para que quede exacto al centavo.
- H3: Como administrador quiero saber qué filas fallaron y por qué, para corregirlas.

## Requisitos funcionales (criterios de aceptación en EARS)

### Guía y archivo
- RF-1: CUANDO el administrador abra la sección, EL SISTEMA mostrará una guía de formato: hoja de ejemplo con aspecto de Excel, qué va en cada columna y qué pasa si está vacía, reglas generales y un botón para descargar la planilla modelo.
- RF-2: EL SISTEMA esperará las columnas Código de Barras, Descripción, Precio Costo, Precio Venta, Existencia, Inv. Minimo, Departamento y Unidad. Solo las tres primeras son obligatorias.
- RF-3: CUANDO el administrador elija un archivo CSV, XLSX o XLS, EL SISTEMA mostrará sus columnas y una vista previa de 10 filas, con la guía plegable («Ver formato esperado»).
- RF-4: SI la extensión no está soportada, ENTONCES EL SISTEMA la rechazará antes de empezar, sin dejar una importación «en curso» bloqueada.

### Mapeo
- RF-5: EL SISTEMA asignará las columnas solas por su nombre, aunque se escriban distinto («Costo», «Cantidad», «Categoría», «EAN»), y permitirá corregirlas a mano.
- RF-6: EL SISTEMA permitirá mapear los campos obligatorios `barcode`, `name` y `net_cost`, y los opcionales `sale_price`, `margin_percent`, `category`, `stock`, `min_stock`, `unit` y `label`, más un margen por defecto (30 %, editable).
- RF-7: EL SISTEMA avisará qué departamentos del archivo no existen como categoría, porque esos productos quedarán sin categoría.

### Importación
- RF-8: CUANDO el administrador pulse Enter o «Importar N filas (Enter)» (fuera de un selector), EL SISTEMA iniciará la importación en segundo plano y consultará el avance cada segundo.
- RF-9: SI el precio de venta es válido y no es menor al costo, ENTONCES EL SISTEMA calculará el margen a partir de él, con el precio exacto al centavo.
- RF-10: SI el precio de venta falta, es inválido o es menor al costo, ENTONCES EL SISTEMA usará el margen por defecto e importará la fila con una advertencia.
- RF-11: SI hay códigos repetidos, ENTONCES EL SISTEMA usará la última fila y generará una advertencia.
- RF-12: SI una fila no tiene código, no tiene nombre o tiene el costo en cero, ENTONCES EL SISTEMA no la importará y la marcará como error.
- RF-13: EL SISTEMA ignorará las filas totalmente vacías y las columnas vacías sin encabezado.
- RF-14: EL SISTEMA aplicará toda la importación en una sola transacción: si algo falla, no cambia nada.
- RF-15: CUANDO termine, EL SISTEMA mostrará «Nuevos», «Actualizados», «Sin cambios» y «Con error», más las tablas «Errores (filas no importadas)» y «Advertencias (filas importadas)» por fila.
- RF-16: CUANDO el administrador pulse Esc en la vista previa o en el resultado («Importar otro archivo (Esc)»), EL SISTEMA volverá al inicio.

## Requisitos no funcionales
- Importación masiva con `csv` y `openpyxl` (Polars descartado por la CPU sin AVX2).
- Dinero con `Decimal` y `ROUND_HALF_UP` en el servidor. El cliente solo muestra.
- La hoja de ejemplo se comparte con la spec 007 (`SpreadsheetSample`).

## Casos límite
- Planilla con filas y columnas vacías al final: se ignoran (RF-13).
- Precio de venta menor al costo: se usa el margen por defecto, con advertencia (RF-10).
- Mismo código en dos filas: vale la última, con advertencia (RF-11).
- Extensión `.ods` o `.txt`: rechazada sin bloquear las importaciones siguientes (RF-4).
- Departamento inexistente: el producto queda sin categoría y se avisa antes de importar (RF-7).

## Fuera de alcance
- Crear categorías desde esta importación: se usa la importación de categorías (spec 007).
- Deshacer una importación ya aplicada.

## Criterios de finalización
- [x] `poetry run pytest` pasa (`tests/unit/infrastructure/test_bulk_price_importer.py`).
- [x] `npm run build` pasa.
- [ ] La planilla modelo se importa con las columnas asignadas solas.
- [ ] Una fila con el precio menor al costo se importa con advertencia, y una sin código queda como error.

## Dudas abiertas
- Ninguna.
