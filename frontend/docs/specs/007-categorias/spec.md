# Spec 007 — Categorías en el panel de administración

> Retroactiva: la feature ya está entregada. Fuente: `doc/CATEGORIAS-EN-PANEL-ADMIN.md` (eliminada; queda en el historial de git).

## Contexto y objetivo
Las categorías solo se podían crear desde el formulario de producto, y crear un nombre repetido daba un error de servidor. Esta feature agrega la sección «Categorías» al panel de administración, para crearlas, renombrarlas, darlas de baja e importarlas desde Excel o CSV sin pasar por los productos. Incluye backend y frontend (constitución §4). Contrato: `backend/docs/architecture/API-CONTRACT.md` §8 (`/api/categories`) y §11 (`POST /api/import/categories`).

## Usuarios / actores
- **Administrador**: único rol que hace cambios. La sección es solo para admin (spec 009).

## Historias de usuario
- H1: Como administrador quiero crear y renombrar categorías rápido con el teclado.
- H2: Como administrador quiero importar las categorías desde la planilla de productos que ya tengo, para no cargarlas a mano.
- H3: Como administrador quiero dar de baja una categoría sin perder la de los productos que la usan.

## Requisitos funcionales (criterios de aceptación en EARS)

### Listado y ABM
- RF-1: CUANDO el administrador abra la sección, EL SISTEMA listará las categorías activas con la cantidad de productos activos que usan cada una.
- RF-2: CUANDO el administrador escriba un nombre en «Nueva categoría…» (con foco al entrar) y pulse Enter o «+ Crear», EL SISTEMA creará la categoría y mostrará «Categoría «X» creada.».
- RF-3: SI existe una categoría dada de baja con ese nombre, sin distinguir mayúsculas ni acentos, ENTONCES EL SISTEMA la reactivará en lugar de crear otra.
- RF-4: SI ya existe una categoría activa con ese nombre, ENTONCES EL SISTEMA rechazará el alta (400) y mostrará el mensaje del backend.
- RF-5: CUANDO el administrador edite el nombre en la fila, EL SISTEMA guardará con Enter y cancelará con Esc.
- RF-6: SI el nombre nuevo está vacío, ENTONCES EL SISTEMA mostrará «El nombre no puede estar vacío.» sin llamar al servidor.
- RF-7: CUANDO el administrador dé de baja una categoría, EL SISTEMA pedirá confirmación y hará una baja lógica: los productos la conservan, pero deja de aparecer en el selector y en el inventario.
- RF-8: SI una operación falla, ENTONCES EL SISTEMA mostrará el `detail` del backend.

### Importación desde Excel
- RF-9: CUANDO el administrador pulse «Importar desde Excel», EL SISTEMA abrirá una guía con una hoja de ejemplo (encabezado «Categoría» en la fila 1 y un nombre por fila) y un botón para descargar la planilla modelo.
- RF-10: EL SISTEMA aceptará archivos XLSX, XLS o CSV y tomará los nombres de la columna «Categoría», «Departamento», «Rubro» o «Nombre». Si no encuentra ninguna, usará la primera.
- RF-11: CUANDO se importe, EL SISTEMA creará las categorías nuevas, reactivará las dadas de baja y contará como existentes las activas, comparando sin mayúsculas ni acentos.
- RF-12: EL SISTEMA omitirá los nombres repetidos dentro del archivo y los de más de 100 caracteres, e informará la fila y el motivo.
- RF-13: EL SISTEMA aplicará toda la importación en una sola transacción: si algo falla, no cambia nada.
- RF-14: CUANDO el administrador elija el archivo y pulse «Importar», EL SISTEMA mostrará «Importando…» y, al terminar, un resumen con «Nuevas», «Reactivadas», «Ya existían» y «Omitidas» (con su fila y motivo), y recargará el listado.
- RF-15: CUANDO el administrador pulse Esc en el modal de importación, EL SISTEMA lo cerrará.

## Requisitos no funcionales
- La hoja de ejemplo (`SpreadsheetSample`) se comparte con la guía de Importar lista (spec 008), sin duplicarla.

## Casos límite
- «Almacén» y «almacen»: son la misma categoría (RF-3, RF-11).
- Planilla de productos completa: toma la columna «Departamento» (RF-10).
- Archivo con nombres repetidos: el primero se importa y los demás se omiten con su fila (RF-12).
- Categoría dada de baja con productos: los productos conservan su `category_id` (RF-7).

## Fuera de alcance
- Borrado físico de categorías.
- Categorías anidadas (subcategorías).
- Asignar categorías a productos en bloque: se hace desde Importar lista (spec 008).

## Criterios de finalización
- [x] `npm run build` pasa.
- [ ] Crear, renombrar (Enter / Esc) y dar de baja funcionan, y el conteo de productos se ve.
- [ ] Crear un nombre existente muestra el error claro, no un error de servidor.
- [ ] Importar la planilla modelo crea las categorías y muestra el resumen.

## Dudas abiertas
- Ninguna.
