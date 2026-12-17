# Plan 010 — ABM de usuarios

> Retroactivo: describe cómo quedó implementado. Spec: `spec.md`.

## Contrato consumido
`backend/docs/architecture/API-CONTRACT.md` §10. Todos los endpoints requieren sesión de admin.

| Método | Ruta | Uso | RF |
|---|---|---|---|
| GET | `/api/users?include_inactive=` | Listado, ordenado por nombre | RF-1, RF-2 |
| POST | `/api/users` | Alta (201) | RF-5, RF-15, RF-17 |
| PUT | `/api/users/{id}` | Edición parcial y reactivación (`is_active: true`) | RF-13, RF-14, RF-22, RF-23, RF-24 |
| DELETE | `/api/users/{id}` | Baja lógica | RF-20, RF-23, RF-24 |

Errores: 400 (nombre vacío, largo o repetido, PIN inválido), 404 (usuario inexistente), 409 (último admin o uno mismo), 422 (`role` o `idle_timeout_minutes` fuera de rango).

## Backend

| Capa | Archivo | Responsabilidad | RF |
|---|---|---|---|
| Puerto | `domain/ports/user_repository.py` | `list_all(include_inactive)` y `count_active_admins()` | RF-1, RF-2, RF-23 |
| Persistencia | `infrastructure/persistence/mariadb_user_repository.py` | Implementación de ambos, con orden por nombre | RF-1 |
| Aplicación | `application/use_cases/manage_users.py` | `CreateUser`, `UpdateUser`, `DeactivateUser`: nombre único entre activos, PIN de 4 dígitos con bcrypt, el cambio de PIN limpia `failed_pin_attempts` y `pin_locked_until`, protección del último admin y de uno mismo. `ValueError` → 400, `NotFoundError` → 404, `ConflictError` → 409 | RF-14, RF-17, RF-18, RF-22, RF-23, RF-24 |
| Web | `infrastructure/web/routers/admin.py` | Los 4 endpoints con `require_admin`. El usuario que actúa sale de la sesión (`auth["user_id"]`) | RF-27 |
| Auth | Validación de sesión por request | Un usuario inactivo invalida su sesión en el siguiente request | RF-21 |

Test: `tests/unit/application/test_manage_users.py`, con repositorio en memoria: alta con PIN verificable con bcrypt, nombre duplicado rechazado y protección del último admin.

## Frontend: `src/features/users/`

| Archivo | Responsabilidad | RF |
|---|---|---|
| `types.ts` | `UserAdmin`, `CreateUserRequest`, `UpdateUserRequest`. `UserRole` se importa de `features/auth` | — |
| `services/usersService.ts` | `list`, `create`, `update`, `deactivate` con `httpClient` | RF-1, RF-2, RF-5, RF-13, RF-20, RF-22 |
| `hooks/useUsers.ts` | Estado del listado (`loading` / `ready` / `error`) y el filtro `includeInactive`. Las acciones recargan el listado al terminar y propagan el error. `errorMessage()` toma el `detail` del `ApiError` | RF-2, RF-4, RF-15, RF-20 |
| `components/UsersView.tsx` | Tabla, «Mostrar inactivos», «(vos)», «Dar de baja» deshabilitado para uno mismo, avisos de éxito y error, pie con la advertencia. `handleSaved` actualiza `useSession.setUser` si el usuario editado es el de la sesión | RF-1–RF-4, RF-16, RF-22, RF-25, RF-26 |
| `components/UserFormModal.tsx` | Alta y edición en un solo modal (`Modal` de `shared`). `validate()` local, `sanitizePin()`, envío solo de los campos que cambiaron, conservación del 0 de bloqueo | RF-5–RF-15, RF-17 |
| `components/DeactivateUserModal.tsx` | Confirmación de baja con el botón enfocado (Enter confirma, Esc cancela) | RF-19, RF-20, RF-23 |
| `index.ts` | Exporta `UsersView` y el tipo `UserAdmin` | — |

Integración: `features/admin/components/AdminPanel.tsx` registra la sección `users` con `adminOnly: true`, dentro del grupo «Gestor de datos» (RF-27, spec 009).

## Decisiones

| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| Baja lógica (`is_active = false`) | Borrado físico | Las ventas y los movimientos referencian al usuario (FK `ON DELETE RESTRICT`) y la auditoría muestra su nombre |
| Un solo modal para alta y edición | Dos formularios | Comparten campos. En la edición el PIN vacío significa «no cambiar» |
| `PUT` parcial con solo los campos que cambiaron | Enviar el objeto completo | Evita pisar cambios ajenos y permite cerrar sin request si no hubo cambios |
| El cambio de PIN destraba el bloqueo por intentos | Un endpoint aparte para destrabar | El admin ya tiene esa acción a mano y no suma UI |
| Protección del último admin y de uno mismo en el servidor (409) | Validar solo en el cliente | Constitución §8: la UI solo ayuda (RF-25) y el permiso real lo valida el servidor |
| Usuario de la sesión tomado de `auth["user_id"]` | Recibirlo en el body | No se puede falsificar desde el cliente |

## Verificación (recorrido manual)

| RF | Pasos |
|---|---|
| RF-1–RF-3 | Entrar como admin a Usuarios: ver orden, columnas y «(vos)». Marcar «Mostrar inactivos» |
| RF-5–RF-11 | «+ Nuevo usuario»: probar nombre vacío, PIN de 3 dígitos, PIN distinto en la confirmación, 0 y 481 minutos. Crear un empleado válido con Enter |
| RF-13 | Editar sin cambiar nada y guardar: se cierra sin aviso |
| RF-14 | Bloquear a un empleado con 5 PIN incorrectos en el login, cambiarle el PIN y comprobar que ingresa |
| RF-16 | Editarse el nombre a uno mismo: el header cambia en el momento |
| RF-17 | Crear un usuario con el nombre de otro activo, en otras mayúsculas: aparece el mensaje del backend |
| RF-19–RF-21 | Dar de baja a un empleado con sesión abierta en otro navegador: su siguiente acción lo saca |
| RF-22 | Reactivarlo desde «Mostrar inactivos» y comprobar que vuelve a ingresar |
| RF-23–RF-25 | Con un único admin, intentar pasarlo a empleado: aparece el 409. El botón «Dar de baja» propio está deshabilitado |
| RF-27 | Entrar como empleado: no aparece la sección |
