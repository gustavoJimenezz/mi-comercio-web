# Spec 012 — Editar mi perfil

> Retroactiva: la feature ya está entregada (commits `aad3c45` y `8aa9b9c`). Fuente: `doc/SDD/EDITAR-MI-PERFIL.md` (eliminada; queda en el historial de git).

## Contexto y objetivo
Hasta esta feature, solo un administrador podía cambiar la foto, el nombre, el bloqueo de pantalla o el PIN de un usuario, desde Administración › Usuarios (spec 010). Un empleado no podía cambiar ni su propio PIN. Esta feature permite que cualquier usuario, admin u operador, edite su propio perfil desde el menú del engranaje del header, con la opción «Editar mi perfil». Para entrar al perfil hay que confirmar el PIN actual, y el servidor lo vuelve a verificar en cada guardado. Además, cada usuario puede desactivar su propio bloqueo por inactividad. Incluye backend y frontend (constitución §4). Contrato: `backend/docs/architecture/API-CONTRACT.md` §2, «Perfil propio».

## Usuarios / actores
- **Usuario con sesión** (admin u operador): edita solo su propio perfil.

## Historias de usuario
- H1: Como empleado quiero cambiar mi PIN sin pedírselo al administrador, para mantenerlo en secreto.
- H2: Como usuario quiero cambiar mi foto y mi nombre para que me reconozcan en el login y en el header.
- H3: Como usuario quiero ajustar o desactivar el bloqueo por inactividad de mi pantalla según cómo trabajo.
- H4: Como dueño del comercio quiero que nadie pueda editar el perfil de otro aprovechando una sesión abierta.

## Requisitos funcionales (criterios de aceptación en EARS)

### Acceso
- RF-1: EL SISTEMA mostrará «Editar mi perfil» en el menú del engranaje a todos los usuarios con sesión, sin importar el rol.
- RF-2: CUANDO el usuario elija «Editar mi perfil», EL SISTEMA abrirá un modal que primero pide el PIN actual, con el foco en ese campo.
- RF-3: EL SISTEMA aceptará en los campos de PIN solo dígitos, hasta 4, y no permitirá continuar con el PIN vacío.
- RF-4: CUANDO el PIN actual sea correcto, EL SISTEMA mostrará el formulario de edición del perfil.
- RF-5: SI el PIN actual es incorrecto, ENTONCES EL SISTEMA mostrará el mensaje del backend, vaciará el campo y devolverá el foco a él, sin cerrar la sesión.
- RF-6: SI el usuario acumula 5 PIN incorrectos seguidos (contando también los del login), ENTONCES EL SISTEMA lo bloqueará 5 minutos y mostrará el mensaje del backend (429).
- RF-7: MIENTRAS la pantalla esté bloqueada, EL SISTEMA no mostrará el modal del perfil.
- RF-8: MIENTRAS el modal del perfil esté abierto, EL SISTEMA desactivará los atajos de teclado del panel de venta.

### Edición
- RF-9: EL SISTEMA permitirá editar foto, nombre, bloqueo de pantalla y PIN. Nunca el rol ni el estado.
- RF-10: EL SISTEMA mostrará los campos de PIN nuevo solo después de pulsar «¿Desea cambiar su PIN?». Pedirá el PIN nuevo dos veces y «No cambiar el PIN» los ocultará y descartará lo escrito.
- RF-11: SI el nombre está vacío, ENTONCES EL SISTEMA no guardará y mostrará «El nombre no puede estar vacío.».
- RF-12: SI se está cambiando el PIN y el nuevo no tiene exactamente 4 dígitos o no coincide con la repetición, ENTONCES EL SISTEMA no guardará y mostrará el motivo.
- RF-13: CUANDO la casilla «Bloquear la pantalla por inactividad» esté marcada, EL SISTEMA pedirá los minutos, un entero de 1 a 480, y no guardará si están fuera de rango.
- RF-14: CUANDO la casilla esté desmarcada, EL SISTEMA guardará `idle_timeout_minutes = 0` y explicará que la pantalla solo se bloquea desde «Bloquear pantalla» del menú.
- RF-15: MIENTRAS el usuario tenga `idle_timeout_minutes = 0`, EL SISTEMA no bloqueará su pantalla por inactividad, ni en el cliente ni en el servidor.
- RF-16: CUANDO se reactive el bloqueo partiendo de 0, EL SISTEMA propondrá 20 minutos.
- RF-17: SI se intenta guardar `idle_timeout_minutes = 0` desde el ABM de usuarios (spec 010), ENTONCES EL SISTEMA lo rechazará (422). El 0 solo se guarda desde el perfil propio.
- RF-18: EL SISTEMA validará la foto igual que en la spec 011: JPG, PNG o WEBP de hasta 1 MB, recortada al cuadrado en el navegador antes de subirla.

### Guardado
- RF-19: EL SISTEMA reenviará el PIN actual verificado (`current_pin`) en cada guardado, y el servidor lo volverá a verificar.
- RF-20: SI el `current_pin` de un guardado es incorrecto, aunque se haya salteado el paso del PIN, ENTONCES EL SISTEMA rechazará el guardado con 403 (nunca 401) y no cerrará la sesión.
- RF-21: CUANDO se guarde, EL SISTEMA enviará solo los campos que cambiaron. Si no cambió ninguno, cerrará el modal sin llamar al servidor.
- RF-22: CUANDO se guarde con una foto nueva, EL SISTEMA subirá primero la foto y después el resto de los cambios.
- RF-23: SI la foto se subió pero el resto falla, ENTONCES EL SISTEMA mostrará el error sin cerrar el modal, y al reintentar no volverá a subir la foto.
- RF-24: CUANDO el guardado termine bien, EL SISTEMA cerrará el modal, y el header, la pantalla de bloqueo y el temporizador de inactividad usarán los valores nuevos sin recargar.
- RF-25: SI el nombre ya existe entre los usuarios activos, ENTONCES EL SISTEMA rechazará el guardado y mostrará el mensaje del backend en el formulario.
- RF-26: MIENTRAS el modal esté abierto, EL SISTEMA guardará con Enter y cerrará sin guardar con Esc o «Cancelar».

## Requisitos no funcionales
- Seguridad: el PIN verificado vive solo en la memoria del modal y se descarta al cerrarlo (constitución §8).
- El PIN incorrecto responde 403 y no 401, porque `httpClient` trata todo 401 como sesión caída y cerraría la sesión.

## Casos límite
- Saltear el paso del PIN llamando directamente a `PUT /api/auth/me`: el servidor verifica `current_pin` igual (RF-20).
- Cambiar el PIN y la foto en el mismo guardado: la foto se sube primero, con el PIN anterior todavía válido (RF-22).
- La subida de la foto anda bien y el `PUT` falla: no se duplica la subida al reintentar (RF-23).
- Usuario bloqueado por intentos mientras está en el paso del PIN: 429 con el mensaje del backend (RF-6).
- Pantalla bloqueada por inactividad con el modal abierto: el modal se oculta (RF-7).
- Quitar la foto cuando no había ninguna: no se envía `remove_avatar`.

## Fuera de alcance
- Cambiar el rol o el estado propios.
- Recuperar un PIN olvidado: lo resuelve un admin desde el ABM (spec 010).
- Editar el perfil de otro usuario (spec 010).

## Criterios de finalización
- [ ] El menú del engranaje muestra «Editar mi perfil» para admins y operadores.
- [ ] Al elegirla se pide el PIN actual, y un PIN incorrecto muestra un error sin cerrar la sesión.
- [ ] Cinco PIN incorrectos seguidos bloquean al usuario 5 minutos.
- [ ] Con el PIN correcto se puede cambiar la foto, el nombre, el bloqueo de pantalla y el PIN.
- [x] El rol y el estado no se pueden cambiar desde el perfil.
- [x] El servidor rechaza un guardado con un `current_pin` incorrecto, aunque se saltee la puerta.
- [ ] El header y el temporizador de inactividad reflejan los cambios sin recargar.
- [ ] Un nombre repetido muestra el mensaje del backend.
- [ ] Desactivar el bloqueo evita que la pantalla se bloquee por inactividad. «Bloquear pantalla» sigue funcionando.
- [x] Contrato actualizado en `backend/docs/architecture/API-CONTRACT.md` §2.

## Dudas abiertas
- Ninguna.
