"""Adaptador MariaDB de ``StockMovementRepository`` (Core SQL).

``record`` aplica el delta sobre ``product_variants.stock`` e inserta el
movimiento en la misma transacción. No hace commit: lo confirma el caller.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend_trade_manager.domain.models.stock_movement import MovementType, StockMovement
from backend_trade_manager.domain.ports.stock_movement_repository import StockMovementRepository
from backend_trade_manager.infrastructure.persistence.tables import (
    product_variants_table,
    stock_movements_table,
)


class MariadbStockMovementRepository:
    """Persistencia de movimientos de stock.

    Args:
        session: Sesión SQLAlchemy activa.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def record(self, movement: StockMovement) -> StockMovement:
        """Aplica el delta al stock de la variante y registra el movimiento.

        Args:
            movement: Movimiento a registrar.

        Returns:
            Movimiento con id asignado (nueva instancia, el original es inmutable).

        Raises:
            ValueError: Si la variante no existe.
        """
        updated = self._session.execute(
            product_variants_table.update()
            .where(product_variants_table.c.id == movement.variant_id)
            .values(stock=product_variants_table.c.stock + movement.quantity_delta)
        )
        if updated.rowcount == 0:
            raise ValueError(f"Variante id={movement.variant_id} no encontrada.")
        result = self._session.execute(
            stock_movements_table.insert().values(
                variant_id=movement.variant_id,
                movement_type=movement.movement_type.value,
                quantity_delta=movement.quantity_delta,
                note=movement.note,
                created_at=movement.created_at,
                user_id=movement.user_id,
            )
        )
        return StockMovement(
            variant_id=movement.variant_id,
            movement_type=movement.movement_type,
            quantity_delta=movement.quantity_delta,
            note=movement.note,
            created_at=movement.created_at,
            user_id=movement.user_id,
            id=result.lastrowid,
        )

    def list_by_variant(self, variant_id: int, limit: int = 200) -> list[StockMovement]:
        """Lista movimientos de una variante, más recientes primero.

        Args:
            variant_id: PK de la variante.
            limit: Máximo de registros.

        Returns:
            Lista de StockMovement.
        """
        rows = self._session.execute(
            select(stock_movements_table)
            .where(stock_movements_table.c.variant_id == variant_id)
            .order_by(stock_movements_table.c.created_at.desc(), stock_movements_table.c.id.desc())
            .limit(limit)
        ).fetchall()
        return [
            StockMovement(
                variant_id=r.variant_id,
                movement_type=MovementType(r.movement_type),
                quantity_delta=Decimal(str(r.quantity_delta)),
                note=r.note,
                created_at=r.created_at,
                user_id=r.user_id,
                id=r.id,
            )
            for r in rows
        ]


_: StockMovementRepository = MariadbStockMovementRepository.__new__(
    MariadbStockMovementRepository
)
