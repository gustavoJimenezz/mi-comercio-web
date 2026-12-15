# SDD — ABM de usuarios

Especificación de la funcionalidad de alta, baja y modificación de usuarios (empleados y administradores) desde el panel de administrador.

## 1. Contexto y objetivo

El sistema ya tiene la entidad `User` (`backend_trade_manager/domain/models/user.py`) con nombre, rol (`admin` | `operator`), `pin_hash` (bcrypt), `is_active`, `idle_timeout_minutes` y bloqueo por intentos de PIN, y la tabla `users`. Pero la API solo expone `GET /api/users` (activos): no hay forma de dar de alta a un empleado, cambiarle el PIN o el rol, ni darlo de baja sin tocar la base a mano.

**Objetivo:** que un administrador gestione los usuarios desde la sección «Usuarios» del panel de administrador.

**Nombre del concepto:** se mantiene «usuarios» (`users`), igual que en el esquema, el contrato y la auditoría (`user_name`). En la UI el rol se muestra como «Administrador» / «Empleado».

**Sin migración:** la tabla `users` ya tiene todas las columnas necesarias.

## 2. Reglas de negocio

| Regla | Detalle | Error |
|---|---|---|
| Nombre | 1 a 100 caracteres, sin espacios al borde. No se repite entre usuarios activos (sin distinguir mayúsculas), porque en el login se elige por nombre | 400 |
| PIN | Exactamente 4 dígitos numéricos. Se guarda con `bcrypt`; nunca se devuelve | 400 |
| Cambio de PIN | Limpia `failed_pin_attempts` y `pin_locked_until`: sirve para destrabar a un empleado bloqueado por intentos | — |
| Bloqueo de pantalla | `idle_timeout_minutes` entero de 1 a 480 (20 por defecto). Lo valida el esquema de Pydantic | 422 |
| Baja lógica | `DELETE` pone `is_active = false`. El historial queda intacto (FK `ON DELETE RESTRICT`) y el nombre sigue saliendo en la auditoría. Efecto inmediato: las sesiones de un usuario inactivo dejan de valer en el próximo request | — |
| Reactivación | `PUT` con `is_active: true`. Vuelve a validar que el nombre no esté repetido | 400 |
| Último admin | No se puede dar de baja ni pasar a empleado al último administrador activo | 409 |
| Uno mismo | Un admin no puede darse de baja ni quitarse el rol de admin a sí mismo (perdería el panel en medio de la sesión) | 409 |
| Permiso | Todos los endpoints piden sesión de admin | 401 / 403 |

## 3. Contrato de la API

| Método | Ruta | Auth | Descripción |
|---|---|---|---|
| GET | `/api/users?include_inactive=false` | admin | Lista los usuarios (activos, o todos) |
| POST | `/api/users` | admin | Alta |
| PUT | `/api/users/{id}` | admin | Edición parcial (nombre, rol, PIN, bloqueo, estado) |
| DELETE | `/api/users/{id}` | admin | Baja lógica |

Respuesta de un usuario (GET, POST, PUT):

```json
{ "id": 2, "name": "Ana", "role": "operator", "is_active": true, "idle_timeout_minutes": 20 }
```

POST:

```json
{ "name": "Ana", "role": "operator", "pin": "4821", "idle_timeout_minutes": 20 }
```

PUT (todos los campos opcionales; los que no se envían no cambian):

```json
{ "name": "Ana López", "role": "admin", "pin": "1357", "idle_timeout_minutes": 30, "is_active": true }
```

Detalle completo en `doc/architecture/API-CONTRACT.md` §10.

## 4. Diseño del backend

| Capa | Archivo | Cambio |
|---|---|---|
| Puerto | `domain/ports/user_repository.py` | `list_all(include_inactive)` y `count_active_admins()` |
| Persistencia | `infrastructure/persistence/mariadb_user_repository.py` | Implementación de ambos (orden por nombre) |
| Aplicación | `application/use_cases/manage_users.py` (nuevo) | `CreateUser`, `UpdateUser`, `DeactivateUser` con las validaciones de §2. Errores: `ValueError` → 400, `NotFoundError` → 404, `ConflictError` → 409 |
| Web | `infrastructure/web/routers/admin.py` | Los 4 endpoints. El usuario que actúa sale siempre de la sesión (`auth["user_id"]`) |

## 5. Diseño del frontend

Feature nuevo `frontend_trade_manager/src/features/users/`:

| Archivo | Responsabilidad |
|---|---|
| `types.ts` | `UserAdmin`, `CreateUserRequest`, `UpdateUserRequest`. `UserRole` se importa de `features/auth` |
| `services/usersService.ts` | Llamadas HTTP con `httpClient` |
| `hooks/useUsers.ts` | Carga, filtro «Mostrar inactivos», acciones y recarga |
| `components/UsersView.tsx` | Tabla: Nombre, Rol, Bloqueo de pantalla, Estado, acciones (Editar, Dar de baja / Reactivar) y botón «Nuevo usuario» |
| `components/UserFormModal.tsx` | Alta y edición: nombre, rol, PIN + confirmación (en edición, vacío = no cambia), minutos de inactividad. Enter guarda, Esc cierra |
| `components/DeactivateUserModal.tsx` | Confirmación de baja |
| `index.ts` | Exporta `UsersView` |

`features/admin/components/AdminPanel.tsx` suma la sección «Usuarios».

## 6. Tests

`tests/unit/application/test_manage_users.py`, con repositorio en memoria: alta con PIN verificable con bcrypt, nombre duplicado rechazado y protección del último admin.

## 7. Criterios de aceptación

- [x] `poetry run pytest` pasa.
- [x] `npm run build` del frontend pasa (TypeScript strict).
- [ ] Un admin crea un empleado y ese empleado aparece en el selector de login y puede ingresar con su PIN.
- [ ] Cambiar el PIN de un empleado bloqueado por intentos lo destraba.
- [ ] Dar de baja a un empleado con sesión abierta corta su sesión en el próximo request; reactivarlo le devuelve el acceso.
- [ ] Intentar dar de baja o pasar a empleado al único admin muestra el error 409 en la UI.
- [x] `API-CONTRACT.md`, `aspectos-tecnicos.md` y `plan-frontend-nuevo.md` actualizados.
