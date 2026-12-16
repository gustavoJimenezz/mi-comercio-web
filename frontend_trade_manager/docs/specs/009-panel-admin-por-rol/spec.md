# Spec 009 — Panel de administración filtrado por rol

> Retroactiva: la feature ya está entregada. Fuente: `doc/PANEL-ADMIN-POR-ROL.md` (eliminada; queda en el historial de git). Incluye el menú plano para el operador (commit `1b45353`), posterior al documento.

## Contexto y objetivo
El panel de administración era exclusivo del admin, y había que ingresar con usuario y PIN para abrirlo. Pero el operador también necesita consultar el inventario, reponer stock y revisar los historiales. Esta feature abre el panel a cualquier usuario con sesión y muestra en el menú lateral solo las secciones de su rol. El operador puede pasar la sesión a un admin cuando lo necesita. Incluye backend (permiso de reposición para el operador y la corrección del alta de usuarios) y frontend (constitución §4).

## Usuarios / actores
- **Administrador**: ve todas las secciones.
- **Operador**: ve Inventario (solo lectura), Reponer stock, Historial de caja e Historial de ventas.

## Historias de usuario
- H1: Como operador quiero consultar el inventario y reponer stock sin pedirle la sesión al admin.
- H2: Como operador quiero pasar a una sesión de admin cuando necesito una sección restringida.
- H3: Como dueño quiero que el operador no pueda editar productos ni ajustar stock.

## Requisitos funcionales (criterios de aceptación en EARS)

### Acceso y menú
- RF-1: CUANDO cualquier usuario con sesión elija «Administración» en el menú del engranaje, EL SISTEMA abrirá el panel con la sesión actual, sin pedir usuario ni PIN.
- RF-2: MIENTRAS la sesión sea de un admin, EL SISTEMA mostrará el submenú plegable «Gestor de datos» (Inventario, Categorías, Importar lista, Usuarios y Equipos autorizados), más Reponer stock, Historial de caja e Historial de ventas.
- RF-3: MIENTRAS la sesión sea de un operador, EL SISTEMA mostrará un menú plano, sin el grupo «Gestor de datos»: Inventario, Reponer stock, Historial de caja e Historial de ventas.
- RF-4: EL SISTEMA abrirá el panel en Inventario y volverá a Inventario si la sección elegida deja de estar permitida (por ejemplo, tras cambiar de sesión).
- RF-5: EL SISTEMA marcará el ítem activo con fondo índigo claro y borde izquierdo índigo (`aria-current="page"`).

### Inventario en solo lectura
- RF-6: MIENTRAS la sesión sea de un operador, EL SISTEMA mostrará el Inventario en modo lectura: puede buscar y consultar, pero no ve «Nuevo producto», «Editar» ni «Borrar».

### Ingresar como administrador
- RF-7: MIENTRAS la sesión sea de un operador, EL SISTEMA mostrará al pie del menú «Ingresar como administrador».
- RF-8: CUANDO el operador lo pulse, EL SISTEMA abrirá un modal igual al login, limitado a usuarios con rol `admin`. Con el PIN correcto, la sesión pasa al admin elegido. Esc o un clic afuera cancelan.
- RF-9: MIENTRAS ese modal esté abierto, EL SISTEMA desactivará los atajos del panel de venta.

### Permisos en el servidor
- RF-10: EL SISTEMA aceptará reposiciones de stock (`RESTOCK`) de cualquier usuario con sesión, y registrará quién las hizo.
- RF-11: SI un operador intenta un ajuste de stock (`ADJUSTMENT`), ENTONCES EL SISTEMA lo rechazará con 403.
- RF-12: SI un operador intenta anular una venta, ENTONCES EL SISTEMA seguirá exigiendo el PIN de un admin (spec 005).
- RF-13: EL SISTEMA exigirá sesión de admin en los endpoints de las secciones restringidas, más allá de que el menú las oculte (constitución §8).

### Corrección
- RF-14: CUANDO se cree un usuario, un equipo autorizado o una sesión, EL SISTEMA les asignará id vacío y no 0, para que el alta no termine en un error 500.

## Requisitos no funcionales
- El menú es solo presentación: el permiso lo valida el servidor (constitución §8).

## Casos límite
- Un operador pasa a admin en medio del panel: el menú se amplía con la sesión nueva (RF-4, RF-8).
- Un admin pasa a operador por otra vía con una sección restringida abierta: vuelve a Inventario (RF-4).
- Un operador intenta un `ADJUSTMENT` por la API directamente: 403 (RF-11).

## Fuera de alcance
- Permisos configurables por usuario o roles nuevos.
- Volver a la sesión del operador después de ingresar como admin: hay que salir y volver a entrar.

## Criterios de finalización
- [x] `npm run build` pasa.
- [ ] El operador ve el menú plano con sus cuatro secciones, y el Inventario sin botones de edición.
- [ ] «Ingresar como administrador» pasa la sesión a un admin y amplía el menú.
- [ ] Un operador repone stock, y un ajuste suyo da 403.
- [ ] Crear un usuario ya no da 500.

## Dudas abiertas
- Ninguna.
