# Plan 012 — Editar mi perfil

> Retroactivo: describe cómo quedó implementado. Spec: `spec.md`.

## Contrato consumido
`backend/docs/architecture/API-CONTRACT.md` §2, «Perfil propio». Los tres endpoints piden una sesión vigente y desbloqueada, de cualquier rol (401 / 423).

| Método | Ruta | Uso | RF |
|---|---|---|---|
| POST | `/api/auth/me/verify-pin` | Puerta del modal: `{ "pin" }` → 204 | RF-4, RF-5, RF-6 |
| PUT | `/api/auth/me` | `{ current_pin, name?, idle_timeout_minutes?, new_pin?, remove_avatar? }` → 200 con el formato de `POST /api/auth/login` | RF-9, RF-14, RF-19–RF-21, RF-25 |
| POST | `/api/auth/me/avatar` | `multipart/form-data` con `file` y `current_pin` → 200 con el formato de login | RF-18, RF-22 |

Errores: 400 (nombre repetido o inválido, PIN nuevo inválido, imagen inválida), 403 (PIN actual incorrecto), 422 (minutos fuera de rango), 429 (bloqueado por intentos).

## Backend

| Capa | Archivo | Responsabilidad | RF |
|---|---|---|---|
| Aplicación | `application/use_cases/manage_own_profile.py` | `VerifyOwnPin`, `UpdateOwnProfile` y `SetOwnAvatar`: verifican el PIN con `VerifyUserPin`, que cuenta los intentos igual que el login, y delegan en `UpdateUser`, `RemoveUserAvatar` y `SetUserAvatar` (specs 010 y 011). No exponen rol ni estado | RF-6, RF-9, RF-19, RF-20, RF-25 |
| Web | `infrastructure/web/routers/auth.py` | Los tres endpoints con `require_auth`. `PinLockedError` → 429, `AuthenticationError` → 403. El esquema del `PUT` acepta `idle_timeout_minutes` de 0 a 480. En `routers/admin.py` el mínimo es 1, así que un 0 en `/api/users` responde 422 | RF-17, RF-20 |
| Dominio | `domain/models/user_session.py` | Con `idle_timeout_minutes <= 0`, la sesión no se considera bloqueada por inactividad | RF-15 |

Test: `tests/unit/application/test_manage_own_profile.py`. Cubre que un PIN actual incorrecto se rechaza y cuenta el intento, que los cambios se aplican, que el rol no cambia y que se rechaza un nombre repetido.

## Frontend

| Archivo | Responsabilidad | RF |
|---|---|---|
| `features/profile/types.ts` | `VerifyPinRequest`, `UpdateProfileRequest`. La respuesta es `SessionUser` de `features/auth` | — |
| `features/profile/services/profileService.ts` | `verifyPin`, `update`, `uploadAvatar` (`postForm` con `current_pin`) | RF-4, RF-19, RF-22 |
| `features/profile/components/ProfileModal.tsx` | Modal en dos pasos. `PinStep` maneja la puerta, el error y el foco. `ProfileForm` incluye foto, nombre, casilla y minutos de bloqueo, campos de PIN ocultos, `validate()` local y envío solo de los campos que cambiaron. Primero sube la foto, después hace el `PUT`, y cada respuesta pasa por `useSession.setUser` | RF-2–RF-5, RF-9–RF-14, RF-16, RF-21–RF-26 |
| `features/profile/index.ts` | Exporta `ProfileModal` | — |
| `shared/lib/resizeAvatar.ts` | Recorte y reducción de la foto. Se movió desde `features/users/lib/` porque ahora lo usan dos features | RF-18 |
| `shared/hooks/useIdleTimer.ts` | No programa el bloqueo si `timeoutMinutes <= 0` | RF-15 |
| `app/layout/AppHeader.tsx` | Opción «Editar mi perfil» en el menú del engranaje | RF-1 |
| `app/layout/AppLayout.tsx`, `app/App.tsx` | Estado `profileOpen`: el modal se renderiza solo si `!locked`, los atajos del panel de venta se desactivan mientras está abierto y se cierra al hacer logout | RF-7, RF-8 |

## Decisiones

| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| Pedir el PIN actual antes de mostrar el formulario | Mostrar el formulario directamente | Con una sesión abierta, otra persona podría cambiar el PIN ajeno |
| El servidor vuelve a verificar `current_pin` en cada guardado | Confiar en la puerta del cliente | Constitución §8: la puerta del cliente es solo presentación |
| PIN incorrecto → 403 | 401 | `httpClient.onAuthError` trata todo 401 como sesión caída y cerraría la sesión |
| Los intentos fallidos cuentan igual que en el login | Un contador aparte | Si no, el perfil serviría para probar PIN por fuerza bruta |
| Subir primero la foto y después el `PUT` | Primero el `PUT` | Si el `PUT` cambia el PIN, la foto ya se subió con el PIN anterior, todavía válido |
| `idle_timeout_minutes = 0` para desactivar el bloqueo, solo desde el perfil | Una columna booleana aparte | Reutiliza la columna existente. Es una decisión personal, que un admin no impone desde el ABM |
| Endpoints `/api/auth/me/*` propios | Reusar `/api/users/{id}` | `/api/users` requiere admin y permite cambiar rol y estado |

## Verificación (recorrido manual)

| RF | Pasos |
|---|---|
| RF-1, RF-2 | Entrar como empleado y como admin: el engranaje muestra «Editar mi perfil». Al elegirla, el foco queda en el PIN |
| RF-5 | Escribir un PIN incorrecto: aparece el error, el campo se vacía y la sesión sigue abierta |
| RF-6 | Escribir 5 PIN incorrectos seguidos: aparece el 429. Esperar 5 minutos o pedir a un admin que cambie el PIN |
| RF-8 | Con el modal abierto, pulsar F2: no se abre «Consultar precio» |
| RF-10–RF-13 | Probar nombre vacío, PIN nuevo de 3 dígitos, repetición distinta, 0 y 481 minutos |
| RF-14, RF-15 | Desmarcar la casilla y guardar: la pantalla no se bloquea tras el tiempo anterior, y «Bloquear pantalla» del menú sigue funcionando |
| RF-17 | Desde Administración › Usuarios no se puede poner 0 |
| RF-21 | Abrir el perfil y guardar sin cambios: el modal se cierra |
| RF-22, RF-24 | Cambiar la foto y el nombre: el header cambia en el momento |
| RF-25 | Usar el nombre de otro usuario activo: aparece el mensaje del backend |
