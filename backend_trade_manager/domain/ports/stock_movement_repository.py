"""Puerto de salida: registro de movimientos de stock."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from backend_trade_manager.domain.models.stock_movement import StockMovement


@runtime_checkable
class StockMovementRepository(Protocol):
    """Puerto de persistencia de ``StockMovement``.

    ``record`` aplica el delta sobre ``product_variants.stock`` y registra
    el movimiento dentro de la misma transacción (sin hacer commit: lo
    confirma el caller).
    """

    def record(self, movement: StockMovement) -> StockMovement:
        """Aplica el movimiento al stock de la variante y lo registra.

        Args:
            movement: Movimiento a registrar.

        Returns:
            Movimiento con id asignado.

        Raises:
            ValueError: Si la variante no existe.
        """
        ...

    def list_by_variant(self, variant_id: int, limit: int = 200) -> list[StockMovement]:
        """Lista los movimientos de una variante, del más reciente al más antiguo.

        Args:
            variant_id: PK de la variante.
            limit: Máximo de registros.

        Returns:
            Lista de movimientos.
        """
        ...
