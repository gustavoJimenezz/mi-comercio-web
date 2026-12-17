# Spec 011 — Avatar de usuario

> Retroactiva: la feature ya está entregada. Fuente: `doc/AVATAR-DE-USUARIO.md` (eliminada; queda en el historial de git).

## Contexto y objetivo
En el login y en el header los usuarios se distinguían solo por el nombre. Esta feature permite que cada usuario tenga una foto de perfil, que se ve en la lista de usuarios, en el login, en la pantalla de bloqueo y en el header. Si no tiene foto, se muestran sus iniciales. Un admin la gestiona desde Administración › Usuarios (spec 010), y cada usuario puede cambiar la suya desde su perfil (spec 012). Incluye backend y frontend (constitución §4). Contrato: `backend/docs/architecture/API-CONTRACT.md` §2 y §10.

## Usuarios / actores
- **Administrador**: sube, cambia o quita la foto de cualquier usuario.
- **Cualquier equipo autorizado**: ve las fotos (por ejemplo, en el login, antes de iniciar sesión).

## Historias de usuario
- H1: Como cajero quiero reconocer mi usuario por la foto en el login, para elegirlo más rápido.
- H2: Como administrador quiero cargar la foto de cada empleado desde su ficha.

## Requisitos funcionales (criterios de aceptación en EARS)

### Visualización
- RF-1: EL SISTEMA mostrará el avatar circular del usuario en la lista de usuarios, en el login, en la pantalla de bloqueo y junto al nombre del cajero en el header.
- RF-2: SI el usuario no tiene foto o la imagen no carga, ENTONCES EL SISTEMA mostrará sus iniciales.
- RF-3: EL SISTEMA tratará el avatar como decorativo (`aria-hidden`), porque el nombre siempre se muestra al lado.
- RF-4: EL SISTEMA servirá la imagen en `GET /api/auth/users/{id}/avatar` a cualquier equipo autorizado, también sin sesión.

### Gestión desde el ABM
- RF-5: EL SISTEMA mostrará en el formulario de alta y edición de usuario los botones «Subir foto» o «Cambiar foto» y «Quitar foto», con vista previa antes de guardar.
- RF-6: CUANDO el administrador elija una imagen, EL SISTEMA la recortará al cuadrado central y la reducirá a 256×256 en el navegador, descartando los metadatos (EXIF, ubicación), y la convertirá a WEBP (o JPEG si el navegador no codifica WEBP).
- RF-7: SI el archivo no es JPG, PNG o WEBP, o no se puede leer, ENTONCES EL SISTEMA mostrará «Elegí una imagen JPG, PNG o WEBP.» o «No se pudo leer la imagen.».
- RF-8: CUANDO se guarde el formulario, EL SISTEMA guardará primero los datos y después subirá o quitará la foto. En un alta, la foto se sube después de crear al usuario, porque necesita su id.
- RF-9: SI los datos se guardan pero la foto falla, ENTONCES EL SISTEMA cerrará el formulario y mostrará «Usuario «X» guardado, pero la foto no: <motivo>». El usuario queda guardado igual.
- RF-10: SI un admin cambia su propia foto o su nombre, ENTONCES EL SISTEMA actualizará el header en el momento.

### Servidor
- RF-11: EL SISTEMA aceptará solo JPG, PNG o WEBP de hasta 1 MB, reconociendo el formato por el contenido del archivo y no por la extensión.
- RF-12: CUANDO se suba una foto, EL SISTEMA la guardará con un nombre nuevo y borrará la anterior, así el navegador nunca muestra una foto vieja en caché.
- RF-13: EL SISTEMA guardará las imágenes en `AVATARS_DIR` (por defecto, `media/avatars`) y en la base solo el nombre del archivo (`users.avatar_filename`).
- RF-14: EL SISTEMA incluirá `avatar_url` (o `null`) en todas las respuestas de usuarios y de sesión.

## Requisitos no funcionales
- La carpeta `AVATARS_DIR` tiene que entrar en los backups junto con la base: sin ella, las fotos se pierden.
- Imagen liviana (pocos KB) gracias al recorte en el navegador.

## Casos límite
- Archivo `.jpg` que en realidad es otro formato: el servidor lo rechaza por el contenido (RF-11).
- Foto vertical o apaisada: se usa el cuadrado central (RF-6).
- «Quitar foto» en un usuario que no tenía: no se llama al servidor.
- Error de red al subir la foto en un alta: el usuario queda creado y se avisa (RF-9).

## Fuera de alcance
- Que cada usuario cambie su propia foto: spec 012.
- Recorte manual (elegir la zona de la imagen).
- Almacenamiento en la nube.

## Criterios de finalización
- [x] `poetry run pytest` pasa (`tests/unit/application/test_manage_user_avatar.py`).
- [x] `npm run build` pasa.
- [ ] Subir una foto desde Usuarios la muestra en la lista, en el login, en el bloqueo y en el header.
- [ ] Un usuario sin foto muestra sus iniciales.
- [ ] Un archivo que no es una imagen se rechaza con un mensaje claro.

## Dudas abiertas
- Ninguna.
