# Spec 006 — Autenticación en dos capas: equipo autorizado con Google y usuario con PIN

> Retroactiva: la feature ya está entregada. Fuente: `doc/AUTENTICACION-EN-DOS-CAPAS.md` (eliminada; queda en el historial de git).

## Contexto y objetivo
Antes bastaba con elegir un usuario y escribir un PIN de 4 dígitos, desde cualquier navegador que llegara al servidor y sin límite de intentos. Además, la sesión y el rol viajaban en una cookie firmada que no se podía revocar. Esta feature agrega dos capas. Primero, el navegador tiene que estar autorizado por una cuenta Google habilitada. Después, cada operador entra con su usuario y su PIN, en una sesión guardada en la base y revocable. Suma el bloqueo de pantalla por inactividad, el bloqueo por intentos fallidos y la autorización de supervisor. Incluye backend y frontend (constitución §4). Contrato: `backend/docs/architecture/API-CONTRACT.md` §2, «Autorización de supervisor» y §10 (`/api/devices`).

## Usuarios / actores
- **Dueño o encargado** con una cuenta Google habilitada (`GOOGLE_ALLOWED_EMAILS`): autoriza cada navegador.
- **Operador / administrador**: ingresa con usuario y PIN desde un equipo autorizado.
- **Administrador**: revoca equipos y autoriza acciones sensibles de un operador.

## Historias de usuario
- H1: Como dueño quiero que solo los navegadores del local que yo autoricé puedan usar el sistema.
- H2: Como cajero quiero ingresar rápido con mi nombre y mi PIN.
- H3: Como cajero quiero que mi pantalla se bloquee si me alejo, sin perder la venta en curso.
- H4: Como administrador quiero revocar un equipo o desactivar a un usuario con efecto inmediato.
- H5: Como administrador quiero autorizar con mi PIN una anulación o un egreso de un operador, sin cambiar su sesión.

## Requisitos funcionales (criterios de aceptación en EARS)

### Equipo autorizado
- RF-1: CUANDO la app arranque, EL SISTEMA consultará el estado del equipo y de la sesión, y mostrará «Cargando…» mientras tanto.
- RF-2: SI el navegador no es un equipo autorizado, ENTONCES EL SISTEMA mostrará «Ingresar con Google», que navega a `/api/auth/google/login` (redirección completa).
- RF-3: CUANDO Google devuelva una cuenta con el email verificado y presente en `GOOGLE_ALLOWED_EMAILS`, EL SISTEMA autorizará el navegador con la cookie `pos_device` y revocará su autorización anterior si la tenía.
- RF-4: SI Google o la cuenta fallan, ENTONCES EL SISTEMA volverá con `?device_error=…`, mostrará el error y lo quitará de la URL.
- RF-5: EL SISTEMA vencerá cada autorización a los `device_auth_days` días (7 por defecto, de 1 a 365), calculados en cada request con el plazo vigente.
- RF-6: CUANDO un admin abra Administración › Equipos autorizados, EL SISTEMA listará los equipos (navegador, cuenta que lo autorizó, fecha de autorización, último uso y vencimiento), marcará «Este equipo» y permitirá revocarlos con confirmación.
- RF-7: CUANDO se revoque un equipo, EL SISTEMA cerrará sus sesiones, mostrará «Equipo revocado.» y recargará la lista. Ese navegador volverá a pedir el ingreso con Google. Si es el equipo actual, se revalida la sesión y la app pasa a «Ingresar con Google».

### Sesión de usuario
- RF-8: MIENTRAS el equipo esté autorizado y no haya sesión, EL SISTEMA mostrará el login con el selector de usuario (con foco al montar) y el PIN. Al elegir un usuario, el foco pasa al PIN y Enter ingresa.
- RF-9: CUANDO el login sea correcto, EL SISTEMA creará una sesión en el servidor (cookie `pos_session`), cerrará la anterior de ese navegador y la vencerá a las 12 horas.
- RF-10: EL SISTEMA validará equipo, sesión y usuario contra la base en cada request y leerá el rol de `users`, nunca de la cookie.
- RF-11: SI el usuario o el PIN son incorrectos, ENTONCES EL SISTEMA mostrará el mismo mensaje del backend en ambos casos.
- RF-12: SI no se puede cargar la lista de usuarios del login, ENTONCES EL SISTEMA mostrará el error (o «No se pudo cargar la lista de operadores.») con el botón «Reintentar».
- RF-13: SI se acumulan 5 PIN incorrectos seguidos (en el login, el desbloqueo o la autorización de supervisor), ENTONCES EL SISTEMA bloqueará al usuario 5 minutos, responderá 429 y no comparará el PIN durante el bloqueo.
- RF-14: CUANDO el usuario elija «Salir», EL SISTEMA cerrará la sesión en el servidor, limpiará el estado local (incluida la caja) y volverá al login.

### Bloqueo de pantalla
- RF-15: CUANDO pasen `idle_timeout_minutes` sin actividad de teclado, mouse o lector, o el usuario elija «Bloquear pantalla», EL SISTEMA superpondrá la pantalla de bloqueo, con la app montada debajo.
- RF-16: MIENTRAS la sesión esté bloqueada, EL SISTEMA responderá 423 a los requests, y el cliente pasará a la pantalla de bloqueo al recibirlo.
- RF-17: CUANDO el usuario escriba su PIN en la pantalla de bloqueo (con foco en el PIN y Enter), EL SISTEMA desbloqueará y conservará la venta en curso.
- RF-18: CUANDO el usuario pulse «Cambiar usuario» o Esc en la pantalla de bloqueo, EL SISTEMA cerrará la sesión.
- RF-19: MIENTRAS haya actividad sin requests, EL SISTEMA avisará al servidor como mucho una vez por minuto, para que no bloquee por su cuenta.
- RF-20: SI el cliente recibe un 401, ENTONCES EL SISTEMA revalidará contra el servidor para saber si cayó la sesión, el equipo o fue un PIN de supervisor incorrecto.

### Autorización de supervisor
- RF-21: SI quien opera no es admin, ENTONCES EL SISTEMA exigirá el usuario y el PIN de un admin en el campo `supervisor` del mismo request para anular una venta o registrar un egreso de caja, sin cambiar la sesión.
- RF-22: EL SISTEMA comprobará el rol del supervisor antes que el PIN, y guardará quién autorizó (`cancel_authorized_by_user_id`, `authorized_by_user_id`) para mostrarlo en los historiales.

## Requisitos no funcionales
- Las cookies `pos_device` y `pos_session` llevan un token aleatorio, y en la base solo se guarda su hash SHA-256.
- La app no arranca sin `SECRET_KEY` (al menos 32 caracteres), `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_ALLOWED_EMAILS` y `PUBLIC_BASE_URL`. `COOKIE_SECURE=false` solo en desarrollo por HTTP.
- Google solo acepta como retorno `http://localhost` o un dominio con HTTPS: en un servidor hace falta un nombre de dominio, no una IP.
- Constitución §8: el frontend no guarda PIN ni tokens.

## Casos límite
- Equipo revocado mientras se opera: el siguiente request da 401, se revalida y aparece «Ingresar con Google» (RF-7, RF-20).
- Usuario desactivado con la sesión abierta: el siguiente request lo saca (RF-10).
- Cuenta quitada de `GOOGLE_ALLOWED_EMAILS`: el equipo deja de valer (RF-5).
- Sin conexión al arrancar: el login muestra el error de red con «Reintentar» (RF-12).
- PIN de supervisor incorrecto: da 401, pero la revalidación confirma que la sesión sigue viva y no se cierra (RF-20).
- Cambio de `device_auth_days`: afecta también a los equipos ya autorizados (RF-5).

## Fuera de alcance
- Editar `device_auth_days` desde la UI: hoy se cambia con `PUT /api/settings`, y queda para la sección «Configuración del negocio».
- Cambiar el bloqueo de pantalla por usuario: specs 010 (admin) y 012 (perfil propio).
- Login con Google por usuario: Google solo autoriza el equipo.

## Criterios de finalización
- [x] `poetry run pytest` pasa (`test_auth_pin.py`, `test_auth_domain.py`).
- [x] `npm run build` pasa.
- [ ] Un navegador nuevo pide Google, y con una cuenta habilitada pasa al login.
- [ ] Cinco PIN incorrectos bloquean 5 minutos.
- [ ] La inactividad bloquea la pantalla sin perder el carrito, y el PIN la desbloquea.
- [ ] Revocar un equipo desde «Equipos autorizados» corta su sesión.
- [ ] Un operador necesita el PIN de un admin para anular una venta.

## Dudas abiertas
- Ninguna.
