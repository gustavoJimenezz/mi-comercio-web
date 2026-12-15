# Panel de administración filtrado por rol

El panel de administración ya no es exclusivo del admin: cualquier usuario con sesión puede entrar, y el menú lateral muestra solo las secciones que le corresponden a su rol. También se corrigió un error que impedía crear usuarios nuevos.

## Cambios realizados
La opción «Administración» del menú del engranaje abre el panel directamente con la sesión actual, sin pedir usuario y PIN. El admin ve todas las secciones. El operador ve Inventario, Reponer stock, Historial de caja e Historial de ventas. Inventario queda en modo lectura para el operador: puede buscar y consultar, pero no ve «Nuevo producto», «Editar» ni «Borrar». Si intenta anular una venta, sigue haciendo falta el PIN de un admin, como antes.

El menú lateral tiene un submenú plegable, «Gestor de datos», que agrupa Inventario, Categorías, Importar lista, Usuarios y Equipos autorizados. Al operador solo le aparece Inventario dentro del grupo. Si un operador necesita el resto, al pie del menú tiene el botón «Ingresar como administrador», que pide usuario admin y PIN y pasa la sesión a ese admin.

Para que el operador pueda reponer stock, el backend ahora acepta reposiciones de cualquier usuario con sesión. Los ajustes de stock (corregir el stock a un valor final o restar por rotura o merma) siguen siendo solo del admin; si un operador lo intenta, recibe un error 403. Cada movimiento sigue quedando registrado con el usuario que lo hizo.

Por último, crear un usuario fallaba con un error 500 aunque el usuario llegaba a guardarse. El motivo era que el usuario nuevo arrancaba con id 0 en lugar de vacío, y el sistema terminaba buscando en la base una fila con id 0 que no existía. Se corrigió en usuarios y también en equipos autorizados y sesiones, que tenían el mismo problema todavía sin síntomas visibles.

## Archivos afectados
En el frontend, `features/admin/components/AdminPanel.tsx` y su `.css` arman el menú filtrado por rol y el submenú «Gestor de datos», y `features/catalog/components/InventoryView.tsx` suma el modo lectura. `app/App.tsx`, `app/layout/AppHeader.tsx` y `features/auth/components/AdminAccessModal.tsx` cambian el acceso: entrada directa y modal solo para pasar a admin. En el backend, `infrastructure/web/routers/admin.py` abre la reposición de stock a cualquier usuario y deja el ajuste solo para el admin, con su test en `tests/unit/infrastructure/test_stock_movement_permissions.py`. La corrección del id está en `domain/models/user.py`, `device.py` y `user_session.py`. El contrato está actualizado en `doc/architecture/API-CONTRACT.md` (sección 7) y el plan en `doc/plan-frontend-nuevo.md` (fila 8).
