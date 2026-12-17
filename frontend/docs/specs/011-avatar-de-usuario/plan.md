# Plan 011 — Avatar de usuario

> Retroactivo: describe cómo quedó implementado. Spec: `spec.md`.

## Contrato consumido
`backend/docs/architecture/API-CONTRACT.md` §2 y §10.

| Método | Ruta | Uso | RF |
|---|---|---|---|
| POST | `/api/users/{id}/avatar` (multipart `file`) | Sube o reemplaza la foto (admin). 400 si no es JPG/PNG/WEBP o supera 1 MB | RF-8, RF-11, RF-12 |
| DELETE | `/api/users/{id}/avatar` | Quita la foto (admin) | RF-8 |
| GET | `/api/auth/users/{id}/avatar` | Sirve la imagen a cualquier equipo autorizado | RF-4 |
| — | `avatar_url` en `/api/users`, `/api/auth/users`, `/api/auth/me` y login | Ruta de la imagen o `null` | RF-14 |

## Backend

| Capa | Archivo | Responsabilidad | RF |
|---|---|---|---|
| Dominio | `domain/models/user.py` | Campo `avatar_filename` | RF-13 |
| Puerto | `domain/ports/avatar_storage.py` | Guardar, borrar y leer imágenes | RF-12, RF-13 |
| Aplicación | `application/use_cases/manage_user_avatar.py` | `SetUserAvatar` y `RemoveUserAvatar`: valida el formato por el contenido y el tamaño, usa un nombre nuevo y borra el anterior | RF-11, RF-12 |
| Infraestructura | `infrastructure/storage/local_avatar_storage.py` | Disco en `AVATARS_DIR` (por defecto `media/avatars`). Se crea en `web/app.py` | RF-13 |
| Web | `routers/admin.py`, `routers/auth.py` | Subir y quitar (admin). Servir la imagen (equipo autorizado) | RF-4, RF-8 |

Test: `tests/unit/application/test_manage_user_avatar.py`.

## Frontend

| Archivo | Responsabilidad | RF |
|---|---|---|
| `shared/components/Avatar.tsx` | Foto o iniciales (también si la imagen falla), tamaños, `aria-hidden` | RF-1–RF-3 |
| `shared/lib/resizeAvatar.ts` | Valida el tipo, recorta al cuadrado central, reduce a 256×256 y convierte a WEBP o JPEG. `AVATAR_ACCEPT`. Se movió desde `features/users/lib/` cuando lo empezó a usar la spec 012 | RF-6, RF-7 |
| `features/users/components/UserFormModal.tsx` | Botones de foto, vista previa (`URL.createObjectURL` con liberación), guardado de datos y después la foto, `avatarError` | RF-5–RF-9 |
| `features/users/components/UsersView.tsx` | Avatar en la lista. `handleSaved` actualiza la sesión si es el propio usuario y avisa si la foto falló | RF-1, RF-9, RF-10 |
| `features/users/hooks/useUsers.ts`, `services/usersService.ts` | `changeAvatar`, `uploadAvatar` y `removeAvatar` | RF-8 |
| `features/auth/components/LoginForm.tsx`, `LockScreen.tsx`, `app/layout/AppHeader.tsx` | Muestran el avatar | RF-1 |

## Decisiones

| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| Archivo en disco y solo el nombre en la base | Guardar la imagen en la base (BLOB) | La base queda liviana. La carpeta se respalda aparte |
| Recorte y reducción en el navegador | Procesar en el servidor | Viaja una imagen de pocos KB, se descartan los metadatos y no hacen falta dependencias de imágenes en el backend |
| Nombre nuevo en cada subida | Mantener el nombre y controlar la caché con headers | Evita las fotos viejas en caché sin configurar nada |
| Formato reconocido por el contenido | Confiar en la extensión | La extensión se puede falsear |
| Primero los datos y después la foto | Un solo request multipart | En el alta hace falta el id. Si la foto falla, los datos no se pierden |
| La imagen se sirve sin sesión, con equipo autorizado | Exigir sesión | El login muestra las fotos antes de iniciar sesión |

## Verificación (recorrido manual)

| RF | Pasos |
|---|---|
| RF-1, RF-2 | Ver la lista, el login, el bloqueo y el header con un usuario con foto y otro sin foto |
| RF-5, RF-6 | Elegir una foto apaisada: la vista previa muestra el centro recortado |
| RF-7, RF-11 | Elegir un PDF: aparece el mensaje. Renombrar un PDF a `.jpg`: el servidor lo rechaza |
| RF-8, RF-9 | Crear un usuario con foto: se crea y aparece con la foto |
| RF-10 | Cambiar la foto propia como admin: el header se actualiza |
