# Tareas 006 — Autenticación en dos capas: equipo autorizado con Google y usuario con PIN

> Retroactivas: documentan lo ya entregado. Completas.

- [x] T1 — Backend de equipos: modelo, autorización con Google, vencimiento, listado y revocación (RF-3, RF-5–RF-7) · Hecho cuando: un email permitido autoriza el equipo y revocarlo cierra sus sesiones.
- [x] T2 — Backend de sesiones: login con PIN, validación por request, bloqueo por intentos e inactividad, supervisor (RF-9–RF-11, RF-13–RF-22) · Hecho cuando: los requests sin sesión dan 401, los de una sesión bloqueada dan 423 y 5 PIN incorrectos traban al usuario.
- [x] T3 — Frontend de ingreso: `authService`, `useSession`, `DeviceLoginView`, `LoginView` y `DevicesView` (RF-1, RF-2, RF-4, RF-6–RF-14) · Hecho cuando: un equipo nuevo pasa por Google, después por el login con PIN, y el admin ve y revoca equipos.
- [x] T4 — Frontend de sesión activa: «Salir», `useIdleTimer`, `LockScreen`, manejo de 401/423 en `httpClient` y `SupervisorFields` (RF-14–RF-21) · Hecho cuando: la inactividad bloquea la pantalla, el PIN la desbloquea y «Cambiar usuario» vuelve al login.

Cobertura: RF-1 a RF-22 aparecen en al menos una tarea.
