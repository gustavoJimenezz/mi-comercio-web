"""Caso de uso: restaurar el carrito borrador desde persistencia.

Carga ``{variant_id: quantity}`` y devuelve las variantes vigentes con la
cantidad recortada al stock disponible.
"""

from __future__ import annotations

from decimal import Decimal

from backend_trade_manager.domain.ports.draft_cart_repository import DraftCartRepository
from backend_trade_manager.domain.ports.product_repository import VariantRepository, VariantView


class RestoreDraftCart:
    """Restaura el carrito en progreso.

    Args:
        draft_repo: Repositorio del borrador.
        variant_repo: Repositorio de variantes (datos vigentes).
    """

    def __init__(self, draft_repo: DraftCartRepository, variant_repo: VariantRepository) -> None:
        self._draft_repo = draft_repo
        self._variant_repo = variant_repo

    def execute(self) -> list[tuple[VariantView, Decimal]]:
        """Ejecuta la restauración.

        Returns:
            Lista ``(VariantView, quantity)``; omite variantes inexistentes,
            dadas de baja o sin stock.
        """
        result: list[tuple[VariantView, Decimal]] = []
        for variant_id, saved_qty in self._draft_repo.load().items():
            view = self._variant_repo.get_by_id(variant_id)
            if view is None or not view.variant.is_active:
                continue
            capped = min(saved_qty, view.variant.stock)
            if capped > 0:
                result.append((view, capped))
        return result
