"""Almacenamiento de avatares en un directorio local del servidor.

El directorio se configura con ``AVATARS_DIR`` (por defecto ``media/avatars``
en la raíz del proyecto). Los nombres los genera el servidor (UUID), nunca el
cliente, y ``resolve`` solo acepta ese formato: no hay forma de leer otro
archivo del disco.
"""

from __future__ import annotations

import os
import re
import uuid
from pathlib import Path
from typing import Optional

#: Directorio por defecto, relativo a la raíz del proyecto.
DEFAULT_AVATARS_DIR = Path(__file__).resolve().parents[3] / "media" / "avatars"

_FILENAME_PATTERN = re.compile(r"^[0-9a-f]{32}\.(jpg|png|webp)$")


def load_avatars_dir() -> Path:
    """Lee ``AVATARS_DIR`` del entorno.

    Returns:
        Directorio de avatares (``DEFAULT_AVATARS_DIR`` si no está definido).
    """
    value = os.environ.get("AVATARS_DIR", "").strip()
    return Path(value).expanduser().resolve() if value else DEFAULT_AVATARS_DIR


class LocalAvatarStorage:
    """Implementación en disco del puerto ``AvatarStorage``.

    Args:
        base_dir: Directorio donde se guardan las imágenes (se crea si falta).
    """

    def __init__(self, base_dir: Path) -> None:
        self._base_dir = base_dir
        self._base_dir.mkdir(parents=True, exist_ok=True)

    def save(self, content: bytes, extension: str) -> str:
        """Escribe la imagen de forma atómica con un nombre UUID.

        Args:
            content: Bytes de la imagen.
            extension: ``jpg``, ``png`` o ``webp``.

        Returns:
            Nombre del archivo guardado.

        Raises:
            ValueError: Si la extensión no es válida.
            OSError: Si falla la escritura.
        """
        filename = f"{uuid.uuid4().hex}.{extension}"
        if not _FILENAME_PATTERN.match(filename):
            raise ValueError(f"Extensión de avatar inválida: {extension!r}.")
        target = self._base_dir / filename
        tmp = target.with_suffix(target.suffix + ".tmp")
        tmp.write_bytes(content)
        os.replace(tmp, target)
        return filename

    def delete(self, filename: str) -> None:
        """Borra el archivo; ignora nombres inválidos o inexistentes.

        Args:
            filename: Nombre devuelto por ``save``.
        """
        path = self.resolve(filename)
        if path is not None:
            path.unlink(missing_ok=True)

    def resolve(self, filename: Optional[str]) -> Optional[Path]:
        """Ruta de un avatar existente.

        Args:
            filename: Nombre guardado en ``users.avatar_filename``.

        Returns:
            Ruta absoluta, o None si el nombre no tiene el formato esperado o
            el archivo no existe.
        """
        if not filename or not _FILENAME_PATTERN.match(filename):
            return None
        path = self._base_dir / filename
        return path if path.is_file() else None
