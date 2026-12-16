"""Puerto para la persistencia del carrito borrador.

Permite recuperar la venta en progreso tras un cierre inesperado.
El borrador almacena únicamente ``{variant_id: quantity}``.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Protocol


class DraftCartRepository(Protocol):
    """Contrato para persistir y restaurar el carrito borrador."""

    def save(self, cart: dict[int, Decimal]) -> None:
        """Persiste el carrito actual.

        Args:
            cart: ``{variant_id: quantity}``; vacío indica carrito limpio.
        """
        ...

    def load(self) -> dict[int, Decimal]:
        """Carga el borrador guardado.

        Returns:
            ``{variant_id: quantity}`` o ``{}`` si no existe o está corrupto.
        """
        ...

    def clear(self) -> None:
        """Elimina el borrador guardado."""
        ...

    def has_draft(self) -> bool:
        """Indica si existe un borrador con ítems.

        Returns:
            True si hay ítems pendientes.
        """
        ...
