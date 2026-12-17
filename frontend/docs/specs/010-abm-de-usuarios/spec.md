# Spec 010 — ABM de usuarios

> Retroactiva: la feature ya está entregada. Fuentes: `doc/SDD/ABM-DE-USUARIOS.md` y `doc/USUARIOS-EN-PANEL-ADMIN.md` (eliminadas; quedan en el historial de git).

## Contexto y objetivo
El sistema tenía la entidad `User` (nombre, rol `admin` | `operator`, PIN con hash bcrypt, `is_active`, `idle_timeout_minutes` y bloqueo por intentos de PIN), pero la API solo listaba los usuarios activos. Para dar de alta a un empleado, cambiarle el PIN o el rol, o darlo de baja, había que editar la base a mano. Esta feature permite que un administrador gestione los usuarios desde la sección «Usuarios» del panel de administración, sin que el sistema pueda quedar sin acceso. Incluye backend y frontend (constitución §4). Contrato: `backend/docs/architecture/API-CONTRACT.md` §10.

## Usuarios / actores
- **Administrador** (`admin`): único rol que ve la sección y opera sobre los usuarios.
- **Empleado** (`operator`): no tiene acceso a la sección. Se ve afectado por el alta, la baja y el cambio de PIN.

## Historias de usuario
- H1: Como administrador quiero dar de alta a un empleado para que pueda ingresar con su propio PIN.
- H2: Como administrador quiero cambiar el nombre, el rol, el PIN o el bloqueo de pantalla de un usuario para mantener los accesos al día.
- H3: Como administrador quiero cambiar el PIN de un empleado bloqueado por intentos para destrabarlo sin tocar la base.
- H4: Como administrador quiero dar de baja a un usuario sin perder su historial, y poder reactivarlo después.
- H5: Como administrador quiero que el sistema me impida quedarme sin administradores.

## Requisitos funcionales (criterios de aceptación en EARS)

### Listado
- RF-1: CUANDO un administrador abra Administración › Usuarios, EL SISTEMA mostrará los usuarios activos ordenados por nombre, con su foto o iniciales, nombre, rol («Administrador» / «Empleado»), bloqueo de pantalla («N min» o «Desactivado» si es 0) y estado.
- RF-2: CUANDO el administrador marque «Mostrar inactivos», EL SISTEMA sumará al listado los usuarios dados de baja, atenuados y con la acción «Reactivar».
- RF-3: EL SISTEMA identificará con «(vos)» la fila del usuario de la sesión.
- RF-4: SI la carga del listado falla, ENTONCES EL SISTEMA mostrará el `detail` del backend o «No se pudieron cargar los usuarios.».

### Alta y edición
- RF-5: CUANDO el administrador pulse «+ Nuevo usuario», EL SISTEMA abrirá el formulario de alta con nombre, rol (Empleado por defecto), PIN, confirmación de PIN y minutos de bloqueo (20 por defecto).
- RF-6: CUANDO el administrador pulse «Editar» en un usuario activo, EL SISTEMA abrirá el mismo formulario con sus datos y el PIN vacío.
- RF-7: MIENTRAS el formulario esté abierto, EL SISTEMA guardará con Enter y cerrará sin guardar con Esc o «Cancelar».
- RF-8: SI el nombre está vacío, ENTONCES EL SISTEMA no enviará el formulario y mostrará «El nombre no puede estar vacío.».
- RF-9: SI en el alta, o en una edición con PIN escrito, el PIN no tiene exactamente 4 dígitos o no coincide con la confirmación, ENTONCES EL SISTEMA no enviará el formulario y mostrará el motivo.
- RF-10: EL SISTEMA aceptará en los campos de PIN solo dígitos, hasta 4.
- RF-11: SI los minutos de bloqueo no son un entero de 1 a 480, ENTONCES EL SISTEMA no enviará el formulario y mostrará el rango válido.
- RF-12: MIENTRAS se edite un usuario que desactivó su bloqueo desde su perfil (`idle_timeout_minutes = 0`, spec 012), EL SISTEMA lo indicará con una ayuda y conservará el 0 si no se cambia el campo.
- RF-13: CUANDO se guarde una edición, EL SISTEMA enviará solo los campos que cambiaron. Si no cambió ninguno, cerrará el formulario sin llamar al servidor.
- RF-14: CUANDO se guarde una edición con PIN nuevo, EL SISTEMA reemplazará el PIN y destrabará al usuario si estaba bloqueado por intentos.
- RF-15: CUANDO el alta o la edición se guarden, EL SISTEMA cerrará el formulario, recargará el listado y mostrará «Usuario «X» creado.» o «Usuario «X» actualizado.».
- RF-16: SI el administrador edita su propio usuario, ENTONCES EL SISTEMA actualizará su nombre en el header sin recargar.
- RF-17: SI el nombre ya existe entre los usuarios activos (sin distinguir mayúsculas), ENTONCES EL SISTEMA rechazará el guardado y mostrará el mensaje del backend en el formulario.
- RF-18: EL SISTEMA guardará el PIN solo como hash y nunca lo devolverá al navegador.

### Baja y reactivación
- RF-19: CUANDO el administrador pulse «Dar de baja», EL SISTEMA pedirá confirmación explicando que el usuario deja de aparecer en el ingreso, que se cierra su sesión abierta y que su historial conserva el nombre.
- RF-20: CUANDO se confirme la baja, EL SISTEMA marcará al usuario como inactivo (baja lógica), recargará el listado y mostrará «Usuario dado de baja.».
- RF-21: MIENTRAS un usuario esté inactivo, EL SISTEMA no lo mostrará en el ingreso y rechazará su sesión abierta en el siguiente request.
- RF-22: CUANDO el administrador pulse «Reactivar», EL SISTEMA lo volverá a activar, validando otra vez que el nombre no esté repetido, y mostrará «Usuario «X» reactivado.».

### Protecciones
- RF-23: SI una baja o un cambio de rol dejaría sin administradores activos, ENTONCES EL SISTEMA lo rechazará (409) y mostrará el mensaje del backend.
- RF-24: SI un administrador intenta darse de baja o quitarse el rol de admin a sí mismo, ENTONCES EL SISTEMA lo rechazará (409) y mostrará el mensaje del backend.
- RF-25: MIENTRAS la fila sea la del usuario de la sesión, EL SISTEMA deshabilitará «Dar de baja» y explicará el motivo en el tooltip.
- RF-26: EL SISTEMA recordará al pie del listado que siempre tiene que quedar al menos un administrador activo.

### Permiso
- RF-27: EL SISTEMA mostrará la sección «Usuarios» solo a usuarios con rol `admin` (spec 009) y exigirá sesión de admin en todos los endpoints de `/api/users` (401 / 403).

## Requisitos no funcionales
- Las sesiones de un usuario dado de baja dejan de valer en el siguiente request, sin esperar a que venzan.
- Textos en español. En la UI el rol se muestra como «Administrador» / «Empleado». En el código y el contrato el concepto sigue siendo `users`.

## Casos límite
- Único administrador activo: no puede darse de baja ni pasar a empleado (RF-23).
- Administrador editándose a sí mismo: puede cambiar nombre, PIN y bloqueo, pero no su rol ni su estado (RF-24). El header se actualiza (RF-16).
- Reactivar a un usuario cuyo nombre ya usa otro activo: se rechaza (RF-22, RF-17).
- Nombre con espacios al borde: se recorta antes de enviarlo y antes de comparar con el actual.
- Edición sin cambios: no se llama al servidor (RF-13).
- Empleado bloqueado por intentos: cambiarle el PIN lo destraba (RF-14).

## Fuera de alcance
- Foto de perfil en el formulario y en el listado: spec 011.
- Edición del perfil propio y desactivación del bloqueo (0): spec 012. Desde este formulario no se puede poner 0.
- Borrado físico de usuarios.
- Roles distintos de `admin` y `operator`.

## Criterios de finalización
- [x] `poetry run pytest` pasa (`tests/unit/application/test_manage_users.py`).
- [x] `npm run build` pasa.
- [ ] Un admin crea un empleado, que aparece en el selector de login y puede ingresar con su PIN.
- [ ] Cambiar el PIN de un empleado bloqueado por intentos lo destraba.
- [ ] Dar de baja a un empleado con sesión abierta corta su sesión en el siguiente request, y reactivarlo le devuelve el acceso.
- [ ] Intentar dar de baja o pasar a empleado al único admin muestra el error 409 en la UI.
- [x] `API-CONTRACT.md` §10, `aspectos-tecnicos.md` y `plan-frontend-nuevo.md` actualizados.

## Dudas abiertas
- Ninguna.
