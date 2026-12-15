"""Casos de uso del avatar de un usuario: subir/reemplazar y quitar.

La imagen se valida por su firma (no por la extensión ni el Content-Type que
manda el cliente) y se guarda con un nombre nuevo en cada subida, así la URL
cambia y el navegador no muestra una versión cacheada.
"""

from __future__ import annotations

import logging
from typing import Optional

from backend_trade_manager.application.use_cases.errors import NotFoundError
from backend_trade_manager.domain.models.user import User
from backend_trade_manager.domain.ports.avatar_storage import AvatarStorage
from backend_trade_manager.domain.ports.user_repository import UserRepository

logger = logging.getLogger(__name__)

#: Tamaño máximo de la imagen. El cliente la recorta a 256x256 antes de subir
#: (unos pocos KB); el límite solo frena archivos sin procesar.
MAX_AVATAR_BYTES = 1024 * 1024

#: Tipo MIME por extensión de los formatos aceptados.
AVATAR_MEDIA_TYPES: dict[str, str] = {
    "jpg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
}


def detect_image_extension(content: bytes) -> Optional[str]:
    """Identifica el formato de una imagen por su firma (magic bytes).

    Args:
        content: Bytes del archivo.

    Returns:
        ``jpg``, ``png`` o ``webp``; None si no es ninguno de esos formatos.
    """
    if content.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "webp"
    return None


def _get_or_404(repo: UserRepository, user_id: int) -> User:
    """Obtiene un usuario o lanza ``NotFoundError``.

    Args:
        repo: Repositorio de usuarios.
        user_id: ID buscado.

    Returns:
        El usuario.

    Raises:
        NotFoundError: Si no existe.
    """
    user = repo.get_by_id(user_id)
    if user is None:
        raise NotFoundError(f"Usuario id={user_id} no encontrado.")
    return user


def _discard(storage: AvatarStorage, filename: Optional[str]) -> None:
    """Borra un archivo de avatar sin propagar errores de disco.

    Un archivo huérfano no rompe nada; fallar la operación por eso sí.

    Args:
        storage: Almacenamiento de avatares.
        filename: Archivo a borrar (None = nada que borrar).
    """
    if filename is None:
        return
    try:
        storage.delete(filename)
    except OSError:
        logger.warning("No se pudo borrar el avatar %s", filename, exc_info=True)


class SetUserAvatar:
    """Sube o reemplaza el avatar de un usuario.

    Args:
        user_repository: Repositorio de usuarios.
        storage: Almacenamiento de avatares.
    """

    def __init__(self, user_repository: UserRepository, storage: AvatarStorage) -> None:
        self._repo = user_repository
        self._storage = storage

    def execute(self, user_id: int, content: bytes) -> User:
        """Valida la imagen, la guarda y la asigna al usuario.

        Primero se escribe el archivo nuevo y después la base; si la base
        falla, el archivo nuevo se borra. El anterior se borra al final.

        Args:
            user_id: Usuario al que se le asigna el avatar.
            content: Bytes de la imagen.

        Returns:
            El usuario actualizado.

        Raises:
            NotFoundError: Si el usuario no existe.
            ValueError: Imagen vacía, demasiado grande o de formato no soportado.
        """
        user = _get_or_404(self._repo, user_id)
        if not content:
            raise ValueError("La imagen está vacía.")
        if len(content) > MAX_AVATAR_BYTES:
            raise ValueError(f"La imagen supera {MAX_AVATAR_BYTES // 1024} KB.")
        extension = detect_image_extension(content)
        if extension is None:
            raise ValueError("Formato de imagen no soportado: usar JPG, PNG o WEBP.")

        previous = user.avatar_filename
        filename = self._storage.save(content, extension)
        user.avatar_filename = filename
        try:
            saved = self._repo.save(user)
        except Exception:
            _discard(self._storage, filename)
            raise
        _discard(self._storage, previous)
        return saved


class RemoveUserAvatar:
    """Quita el avatar de un usuario.

    Args:
        user_repository: Repositorio de usuarios.
        storage: Almacenamiento de avatares.
    """

    def __init__(self, user_repository: UserRepository, storage: AvatarStorage) -> None:
        self._repo = user_repository
        self._storage = storage

    def execute(self, user_id: int) -> User:
        """Deja al usuario sin avatar y borra el archivo (idempotente).

        Args:
            user_id: Usuario a modificar.

        Returns:
            El usuario actualizado.

        Raises:
            NotFoundError: Si el usuario no existe.
        """
        user = _get_or_404(self._repo, user_id)
        previous = user.avatar_filename
        if previous is None:
            return user
        user.avatar_filename = None
        saved = self._repo.save(user)
        _discard(self._storage, previous)
        return saved
