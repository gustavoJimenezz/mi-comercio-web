# Usuarios en el panel de administrador

El panel de administrador tiene una sección nueva, «Usuarios», en el menú lateral. Desde ahí un admin da de alta empleados y administradores, les cambia el nombre, el rol, el PIN o el tiempo de bloqueo de pantalla, y los da de baja o los reactiva, sin tocar la base de datos a mano.

## Cambios realizados
La sección muestra una tabla con cada usuario, su rol («Administrador» o «Empleado»), los minutos sin actividad tras los que se bloquea su pantalla y su estado. Por defecto solo se ven los activos; la casilla «Mostrar inactivos» suma los dados de baja, que se pueden reactivar con un clic.

El alta y la edición usan el mismo formulario: nombre, rol, PIN de 4 dígitos con confirmación y minutos de bloqueo (20 por defecto). Al editar, si el PIN se deja vacío no cambia; si se cambia, además se destraba al usuario que haya quedado bloqueado por intentos fallidos. El nombre no puede repetirse entre usuarios activos, porque en el login se elige por nombre. El PIN se guarda solo como hash y nunca vuelve al navegador.

La baja es lógica y pide confirmación. El usuario deja de aparecer en el ingreso, su sesión abierta se corta en la siguiente acción y sus ventas y movimientos siguen mostrando su nombre. Para no dejar el sistema sin acceso, no se puede dar de baja ni pasar a empleado al último administrador activo, y un admin no puede hacerse eso a sí mismo; en esos casos se muestra un mensaje claro. No hizo falta migración: la tabla de usuarios ya tenía todo lo necesario.

## Archivos afectados
En el backend, `application/use_cases/manage_users.py` reúne las reglas del alta, la edición y la baja, y `routers/admin.py` expone `POST`, `PUT` y `DELETE /api/users`, además de ampliar el listado con la opción de incluir inactivos. El repositorio de usuarios (`domain/ports/user_repository.py` y `mariadb_user_repository.py`) suma el listado completo y el conteo de admins activos. En el frontend, la sección vive en el feature nuevo `features/users/` (`UsersView.tsx`, `UserFormModal.tsx` y `DeactivateUserModal.tsx`) y se registra en `AdminPanel.tsx`. El test está en `tests/unit/application/test_manage_users.py`. El contrato está actualizado en `doc/architecture/API-CONTRACT.md` (sección 10) y la especificación completa en `doc/SDD/ABM-DE-USUARIOS.md`.
