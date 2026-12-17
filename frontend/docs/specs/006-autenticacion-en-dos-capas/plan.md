# Plan 006 — Autenticación en dos capas

> Retroactivo: describe cómo quedó implementado. Spec: `spec.md`.

## Contrato consumido
`backend/docs/architecture/API-CONTRACT.md` §2 y §10.

| Método | Ruta | Uso | RF |
|---|---|---|---|
| GET | `/api/auth/google/login` → `/api/auth/google/callback` | Autorización del equipo con OIDC (redirección completa) | RF-2–RF-4 |
| GET | `/api/auth/device` | `{ authorized, google_email }` | RF-1 |
| GET | `/api/auth/users` | Usuarios activos para el selector del login | RF-8, RF-12 |
| POST | `/api/auth/login` | Usuario + PIN → sesión | RF-8, RF-9, RF-11, RF-13 |
| GET | `/api/auth/me` | Sesión activa (`locked` indica si la pantalla está bloqueada) | RF-1, RF-19, RF-20 |
| POST | `/api/auth/lock` / `/api/auth/unlock` / `/api/auth/logout` | Bloqueo, desbloqueo y cierre de sesión | RF-14, RF-15, RF-17, RF-18 |
| GET / DELETE | `/api/devices`, `/api/devices/{id}` | Listar y revocar equipos (admin) | RF-6, RF-7 |
| campo `supervisor` | `POST /api/sales/{id}/cancel`, `POST /api/cash/movements` | Autorización de un admin dentro del request | RF-21, RF-22 |

## Backend

| Capa | Archivo | Responsabilidad | RF |
|---|---|---|---|
| Dominio | `domain/models/device.py`, `user_session.py` | Equipos y sesiones (vencimientos e inactividad) | RF-5, RF-9, RF-15 |
| Dominio | `domain/models/user.py`, `store_settings.py` | Inactividad e intentos fallidos. `device_auth_days` | RF-5, RF-13 |
| Puertos | `domain/ports/auth_repository.py` | Persistencia de equipos y sesiones | — |
| Aplicación | `use_cases/authorize_device.py` | Autorizar, validar, listar y revocar equipos | RF-3, RF-5–RF-7 |
| Aplicación | `use_cases/user_session.py` | Iniciar, resolver, bloquear, desbloquear y cerrar sesiones | RF-9, RF-14–RF-18 |
| Aplicación | `use_cases/authenticate_user.py`, `authorize_supervisor.py` | PIN con bloqueo por intentos. Rol del supervisor antes que el PIN | RF-11, RF-13, RF-21, RF-22 |
| Aplicación | `use_cases/cancel_sale.py`, `add_cash_movement.py` | Registran quién autorizó | RF-22 |
| Persistencia | `persistence/mariadb_auth_repository.py`, `tables.py`, `mappings.py` | Tablas `devices` y `user_sessions` | — |
| Web | `web/security.py` | Configuración obligatoria, cookies y cliente de Google (Authlib) | RF-3 |
| Web | `web/dependencies.py` | Resuelve equipo, sesión y supervisor en cada request (401/423/429) | RF-10, RF-16, RF-21 |
| Web | `routers/auth.py`, `routers/admin.py`, `routers/cash.py` | Flujo de Google, login, bloqueo, equipos y supervisor | RF-2–RF-22 |

Tests: `tests/unit/application/test_auth_pin.py`, `tests/unit/domain/test_auth_domain.py`.

## Frontend

| Archivo | Responsabilidad | RF |
|---|---|---|
| `features/auth/hooks/useSession.ts` | Store Zustand con los estados `checking`, `no-device`, `anonymous`, `authenticated` y `locked`. `restore`, `revalidate`, `setUser`, `lock`, `unlock` y `logout`. Se suscribe a `onAuthError`: 423 pasa a bloqueado y 401 revalida | RF-1, RF-14–RF-17, RF-20 |
| `features/auth/components/DeviceLoginView.tsx` | «Ingresar con Google» y el error `?device_error` (lo limpia de la URL) | RF-2, RF-4 |
| `features/auth/components/LoginView.tsx`, `LoginForm.tsx`, `hooks/useLoginForm.ts` | Selector de usuario y PIN con manejo de foco y Enter. Error de carga con «Reintentar». `LoginForm` se comparte con el acceso de administrador | RF-8, RF-11–RF-13 |
| `features/auth/components/LockScreen.tsx` | Superposición con el PIN, Enter desbloquea, Esc o «Cambiar usuario» cierran la sesión | RF-15, RF-17, RF-18 |
| `features/auth/components/DevicesView.tsx` | Admin › Equipos autorizados: lista (navegador, cuenta, autorizado, último uso, vence), «Este equipo», revocar con confirmación. Si es el equipo actual, `revalidate()` | RF-6, RF-7 |
| `features/auth/components/SupervisorFields.tsx`, `hooks/useSupervisorForm.ts` | Campos de admin + PIN para operadores, `ready` y `resetPin` | RF-21 |
| `features/auth/services/authService.ts` | Llamadas de `/api/auth/*` y `/api/devices` | RF-1–RF-18 |
| `shared/hooks/useIdleTimer.ts` | Inactividad (`timeoutMinutes`) y `onActivity`, como mucho una vez por minuto | RF-15, RF-19 |
| `shared/lib/httpClient.ts` | `onAuthError` para los 401 y 423 | RF-16, RF-20 |
| `app/App.tsx` | Elige la pantalla según `status`. `useIdleTimer` llama a `lock`, y el keep-alive a `revalidate`. Al salir hace `resetCash` | RF-1, RF-14, RF-15, RF-19 |
| `app/layout/AppHeader.tsx` | «Bloquear pantalla» y «Salir» en el menú del engranaje | RF-14, RF-15 |

## Decisiones

| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| Dos capas: Google para el equipo y PIN para el usuario | Solo PIN | El PIN de 4 dígitos es débil si cualquier navegador llega al servidor |
| Sesiones en la base con un token aleatorio (se guarda solo el hash) | Cookie firmada con el rol | Se pueden revocar al instante, y una copia de la base no permite armar cookies |
| Rol leído de `users` en cada request | Rol en la cookie | Desactivar a un usuario o cambiarle el rol tiene efecto inmediato |
| La pantalla de bloqueo se superpone con la app montada | Desmontar la app | No se pierde la venta en curso |
| Supervisor dentro del mismo request | Cambiar la sesión o un endpoint `verify-admin-pin` aparte | No cambia la sesión, y el aval queda atado a la acción concreta |
| Mismo mensaje si falla el usuario o el PIN | Mensajes distintos | No revela qué usuarios existen |

## Verificación (recorrido manual)

| RF | Pasos |
|---|---|
| RF-2–RF-4 | Navegador en incógnito: aparece «Ingresar con Google». Probar una cuenta no habilitada (error) y una habilitada (login) |
| RF-8, RF-11, RF-13 | Elegir un usuario: el foco va al PIN. Con un PIN incorrecto, mismo mensaje. Con 5 seguidos, 429 |
| RF-15–RF-18 | Cargar el carrito, esperar el bloqueo o usar «Bloquear pantalla», y desbloquear: el carrito sigue. Pulsar Esc en el bloqueo: se cierra la sesión |
| RF-6, RF-7 | Revocar otro equipo desde «Equipos autorizados»: su siguiente acción pide Google |
| RF-21 | Como operador, anular una venta: pide admin y PIN |
