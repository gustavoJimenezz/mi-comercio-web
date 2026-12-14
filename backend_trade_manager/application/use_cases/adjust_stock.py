"""Caso de uso: reposición o ajuste manual de stock de una variante.

Toda modificación manual de stock pasa por aquí para quedar auditada en
``stock_movements``. El caller confirma la transacción (commit).
"""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from backend_trade_manager.application.use_cases.errors import NotFoundError
from backend_trade_manager.domain.models.stock_movement import MovementType, StockMovement
from backend_trade_manager.domain.models.unit import to_quantity, validate_quantity
from backend_trade_manager.domain.ports.product_repository import VariantRepository
from backend_trade_manager.domain.ports.stock_movement_repository import StockMovementRepository

_MANUAL_TYPES = {MovementType.RESTOCK, MovementType.ADJUSTMENT}


class AdjustStock:
    """Registra un movimiento manual (RESTOCK / ADJUSTMENT).

    Args:
        variant_repo: Consulta de variantes (con bloqueo de fila).
        movement_repo: Registro de movimientos (aplica el delta al stock).
    """

    def __init__(
        self,
        variant_repo: VariantRepository,
        movement_repo: StockMovementRepository,
    ) -> None:
        self._variant_repo = variant_repo
        self._movement_repo = movement_repo

    def execute(
        self,
        variant_id: int,
        movement_type: MovementType | str,
        quantity_delta: Optional[Decimal] = None,
        target_stock: Optional[Decimal] = None,
        note: Optional[str] = None,
        *,
        user_id: int,
    ) -> StockMovement:
        """Aplica el movimiento.

        Se informa ``quantity_delta`` (variación) o ``target_stock`` (stock
        final deseado; solo para ADJUSTMENT, el delta se calcula).

        Args:
            variant_id: Variante a ajustar.
            movement_type: ``RESTOCK`` o ``ADJUSTMENT``.
            quantity_delta: Variación (+/−).
            target_stock: Stock final deseado.
            note: Observación.
            user_id: Usuario que registra el movimiento.

        Returns:
            Movimiento registrado.

        Raises:
            NotFoundError: Si la variante no existe.
            ValueError: Parámetros inválidos, cantidad fraccionaria en unidad
                discreta o stock resultante negativo.
        """
        movement_type = MovementType(movement_type)
        if movement_type not in _MANUAL_TYPES:
            raise ValueError("Solo se permiten movimientos manuales RESTOCK o ADJUSTMENT.")
        if (quantity_delta is None) == (target_stock is None):
            raise ValueError("Indicá la variación o el stock final, no ambos.")

        view = self._variant_repo.get_by_id(variant_id, lock=True)
        if view is None:
            raise NotFoundError(f"Variante id={variant_id} no encontrada.")
        variant = view.variant

        if target_stock is not None:
            if movement_type is not MovementType.ADJUSTMENT:
                raise ValueError("El stock final solo puede indicarse en un ADJUSTMENT.")
            target = to_quantity(target_stock)
            if target < 0:
                raise ValueError("El stock final no puede ser negativo.")
            delta = target - variant.stock
            if delta == 0:
                raise ValueError("El stock indicado es igual al actual.")
        else:
            delta = to_quantity(quantity_delta)

        # Valida la magnitud contra la unidad (fracciones solo en KG, LT, …).
        validate_quantity(variant.unit, abs(delta))
        if variant.stock + delta < 0:
            raise ValueError(
                f"El ajuste dejaría stock negativo: actual={variant.stock}, variación={delta}"
            )

        movement = StockMovement(
            variant_id=variant_id,
            movement_type=movement_type,
            quantity_delta=delta,
            note=note,
            user_id=user_id,
        )
        return self._movement_repo.record(movement)
