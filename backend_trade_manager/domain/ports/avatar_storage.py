"""Puerto de almacenamiento de imágenes de avatar de usuarios."""

from __future__ import annotations

from typing import Protocol


class AvatarStorage(Protocol):
    """Guarda y borra los archivos de avatar; la base solo guarda su nombre."""

    def save(self, content: bytes, extension: str) -> str:
        """Guarda una imagen con un nombre nuevo e irrepetible.

        Args:
            content: Bytes de la imagen (ya validada).
            extension: Extensión sin punto (``jpg``, ``png`` o ``webp``).

        Returns:
            Nombre del archivo guardado (sin directorio).
        """
        ...

    def delete(self, filename: str) -> None:
        """Borra un archivo; no falla si ya no existe.

        Args:
            filename: Nombre devuelto por ``save``.
        """
        ...
