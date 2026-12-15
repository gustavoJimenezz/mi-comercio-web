# Avatar de usuario

Cada usuario puede tener una foto de perfil. Un admin la sube, la cambia o la quita desde Administración › Usuarios, y la foto se ve en la lista de usuarios, en el login, en la pantalla de bloqueo y junto al nombre del cajero en el header. Si el usuario no tiene foto, se muestran sus iniciales.

## Cambios realizados
La imagen se guarda como archivo en el servidor, dentro de la carpeta que indica la variable `AVATARS_DIR`; si no se configura, se usa `media/avatars` en la raíz del proyecto. La base guarda solo el nombre del archivo en la columna nueva `users.avatar_filename`. Esa carpeta tiene que entrar en los backups junto con la base: sin ella las fotos se pierden.

Antes de subir la foto, el navegador la recorta al cuadrado central y la reduce a 256×256. Así viaja una imagen de pocos KB y se descartan los datos ocultos de la foto original, como la ubicación. El servidor acepta solo JPG, PNG o WEBP de hasta 1 MB y reconoce el formato por el contenido del archivo, no por su extensión. Cada subida usa un nombre nuevo, así el navegador nunca muestra una foto vieja guardada en caché, y el archivo anterior se borra.

En el formulario de alta y edición hay botones para subir, cambiar o quitar la foto, con vista previa. En un alta, la foto se sube después de crear el usuario; si los datos se guardan pero la foto falla, aparece un aviso y el usuario queda creado igual. Si un admin cambia su propia foto o su nombre, el header se actualiza en el momento.

Para activarlo hay que aplicar la migración con `poetry run alembic upgrade head`.

## Archivos afectados
En el backend, la migración `alembic/versions/0008_user_avatar.py` agrega la columna, que también se suma a `tables.py` y a la entidad `domain/models/user.py`. Las reglas de subir y quitar la foto están en `application/use_cases/manage_user_avatar.py`, que usa el puerto `domain/ports/avatar_storage.py`; el guardado en disco lo hace `infrastructure/storage/local_avatar_storage.py`, que se crea en `web/app.py`. `routers/admin.py` expone `POST` y `DELETE /api/users/{id}/avatar` (solo admin), y `routers/auth.py` sirve la imagen en `GET /api/auth/users/{id}/avatar` para cualquier equipo autorizado. Todas las respuestas de usuarios y de sesión suman el campo `avatar_url`.

En el frontend, el componente compartido `shared/components/Avatar.tsx` muestra la foto o las iniciales, y `features/users/lib/resizeAvatar.ts` recorta la imagen. El formulario `UserFormModal.tsx`, la lista `UsersView.tsx`, el login (`LoginForm.tsx`), la pantalla de bloqueo (`LockScreen.tsx`) y el header (`AppHeader.tsx`) ya usan el avatar.

El test está en `tests/unit/application/test_manage_user_avatar.py`. El contrato está actualizado en `doc/architecture/API-CONTRACT.md` (secciones 2 y 10), el esquema en `doc/aspectos-tecnicos.md` y la variable nueva en `.env.example`.
