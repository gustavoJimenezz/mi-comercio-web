# SDD — Editar mi perfil

Especificación de la edición del perfil propio (avatar, nombre, bloqueo de pantalla y PIN) desde el menú del engranaje del header.

## 1. Contexto y objetivo

Hoy solo un administrador, desde Administración › Usuarios, puede cambiar la foto, el nombre, el bloqueo de pantalla o el PIN de un usuario. Un empleado no puede cambiar ni su propio PIN.

**Objetivo:** que cualquier usuario (admin u operador) edite su propio perfil desde el menú del engranaje, con la opción «Editar mi perfil».

**Sin migración:** la tabla `users` ya tiene todas las columnas, incluido `avatar_filename`.

## 2. Reglas de negocio

| Regla | Detalle | Error |
|---|---|---|
| Puerta de PIN | Al elegir «Editar mi perfil» se pide el PIN actual; con el PIN correcto se abre el panel de edición | 403 |
| El servidor no confía en la puerta | Cada guardado reenvía el PIN actual (`current_pin`) y el servidor lo vuelve a verificar | 403 |
| Bloqueo por intentos | Los PIN incorrectos cuentan igual que en el login: 5 fallos seguidos bloquean al usuario 5 minutos | 429 |
| PIN incorrecto ≠ 401 | Se responde 403: el cliente trata todo 401 como sesión caída y cerraría la sesión | — |
| Campos editables | Avatar, nombre, `idle_timeout_minutes` y PIN. Nunca el rol ni el estado | — |
| Validaciones | Las mismas del ABM de usuarios: nombre de 1 a 100 caracteres y sin repetir entre activos, PIN de 4 dígitos, minutos de 1 a 480 (o 0, ver abajo), imagen JPG/PNG/WEBP de hasta 1 MB | 400 / 422 |
| Cambio de PIN | Los campos están ocultos detrás del enlace «¿Desea cambiar su PIN?»; al abrirlos se pide el PIN nuevo dos veces (en el cliente). «No cambiar el PIN» los vuelve a ocultar | — |
| Desactivar el bloqueo | La casilla «Bloquear la pantalla por inactividad» destildada guarda `idle_timeout_minutes = 0`: ni el cliente ni el servidor bloquean por inactividad; solo «Bloquear pantalla» del menú. Solo desde el perfil propio | 422 |
| Efecto inmediato | El header, la pantalla de bloqueo y el temporizador de inactividad usan los valores nuevos sin recargar | — |
| Permiso | Sesión vigente y desbloqueada (cualquier rol) | 401 / 423 |

## 3. Contrato de la API

| Método | Ruta | Auth | Descripción |
|---|---|---|---|
| POST | `/api/auth/me/verify-pin` | auth | Verifica el PIN actual (puerta del panel) |
| PUT | `/api/auth/me` | auth | Edita nombre, bloqueo de pantalla y PIN, o quita la foto |
| POST | `/api/auth/me/avatar` | auth | Sube o reemplaza la foto |

`POST /api/auth/me/verify-pin` → **204**

```json
{ "pin": "1234" }
```

`PUT /api/auth/me` (todo opcional salvo `current_pin`) → **200** con el formato de `POST /api/auth/login`

```json
{ "current_pin": "1234", "name": "Ana López", "idle_timeout_minutes": 30, "new_pin": "1357", "remove_avatar": false }
```

`POST /api/auth/me/avatar`: `multipart/form-data` con `file` y `current_pin` → **200** con el formato de `POST /api/auth/login`.

Detalle completo en `doc/architecture/API-CONTRACT.md` §2.

## 4. Diseño del backend

| Capa | Archivo | Cambio |
|---|---|---|
| Aplicación | `application/use_cases/manage_own_profile.py` | `VerifyOwnPin`, `UpdateOwnProfile` y `SetOwnAvatar`: verifican el PIN con `VerifyUserPin` y delegan en `UpdateUser`, `RemoveUserAvatar` y `SetUserAvatar` |
| Web | `infrastructure/web/routers/auth.py` | Los tres endpoints, con `require_auth`. `PinLockedError` → 429, `AuthenticationError` → 403 |

## 5. Diseño del frontend

| Archivo | Cambio |
|---|---|
| `shared/lib/resizeAvatar.ts` | Se mueve desde `features/users/lib/`: ahora lo usan dos features |
| `features/profile/` | Feature nuevo: `types.ts`, `services/profileService.ts`, `components/ProfileModal.tsx` (dos pasos: PIN y edición) |
| `app/layout/AppHeader.tsx` | Opción «Editar mi perfil» en el menú del engranaje |
| `app/layout/AppLayout.tsx`, `app/App.tsx` | Abren y renderizan el modal |

Al guardar, primero se sube la foto (si cambió) y después el `PUT`: si el `PUT` cambia el PIN, la foto ya se subió con el anterior. Cada respuesta actualiza el usuario de la sesión (`useSession.setUser`).

## 6. Tests

`tests/unit/application/test_manage_own_profile.py`: PIN actual incorrecto rechazado (y cuenta el intento), cambios aplicados, rol sin cambios y nombre repetido rechazado.

## 7. Criterios de aceptación

- [ ] El menú del engranaje muestra «Editar mi perfil» para admins y operadores.
- [ ] Al elegirla se pide el PIN actual; un PIN incorrecto muestra un error sin cerrar la sesión.
- [ ] Cinco PIN incorrectos seguidos bloquean al usuario 5 minutos.
- [ ] Con el PIN correcto se puede cambiar la foto, el nombre, el bloqueo de pantalla y el PIN.
- [x] El rol y el estado no se pueden cambiar desde el perfil.
- [x] El servidor rechaza un guardado con un `current_pin` incorrecto, aunque se saltee la puerta.
- [ ] El header y el temporizador de inactividad reflejan los cambios sin recargar.
- [ ] Un nombre repetido muestra el mensaje del backend.
- [x] Contrato actualizado en `doc/architecture/API-CONTRACT.md`.
