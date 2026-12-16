"""Caso de uso: obtener una variante vendible por su código de barras."""

from __future__ import annotations

from typing import Optional

from backend_trade_manager.domain.ports.product_repository import VariantRepository, VariantView


class GetProductByCode:
    """Busca una variante activa por código de barras.

    Args:
        variant_repo: Repositorio de variantes.
    """

    def __init__(self, variant_repo: VariantRepository) -> None:
        self._repo = variant_repo

    def execute(self, barcode: str) -> Optional[VariantView]:
        """Busca la variante.

        Args:
            barcode: Código de barras.

        Returns:
            VariantView o None si no existe.

        Raises:
            ValueError: Si el código está vacío.
        """
        if not barcode or not barcode.strip():
            raise ValueError("El código de barras no puede estar vacío.")
        return self._repo.get_by_barcode(barcode.strip())
