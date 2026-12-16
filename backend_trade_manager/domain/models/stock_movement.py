"""Entidad de dominio StockMovement.

Registro inmutable de cada variación de stock de una variante. Toda
modificación de ``product_variants.stock`` debe ir acompañada de su
movimiento, para auditar ventas, anulaciones, reposiciones y ajustes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Optional

from .unit import to_quantity


class MovementType(str, Enum):
    """Motivo del movimiento de stock.

    Attributes:
        SALE: Venta (delta negativo).
        SALE_CANCEL: Anulación de venta (delta positivo).
        RESTOCK: Reposición/compra (delta positivo).
        ADJUSTMENT: Ajuste manual o por inventario (delta ±).
    """

    SALE = "SALE"
    SALE_CANCEL = "SALE_CANCEL"
    RESTOCK = "RESTOCK"
    ADJUSTMENT = "ADJUSTMENT"


_NEGATIVE_ONLY = {MovementType.SALE}
_POSITIVE_ONLY = {MovementType.SALE_CANCEL, MovementType.RESTOCK}


@dataclass(frozen=True)
class StockMovement:
    """Movimiento de stock de una variante.

    Attributes:
        variant_id: FK a la variante afectada.
        movement_type: Motivo del movimiento.
        quantity_delta: Variación (+ ingreso, − egreso), 3 decimales, ≠ 0.
        note: Observación opcional (máx. 250 caracteres).
        created_at: Momento del movimiento.
        user_id: Usuario que originó el movimiento (None en registros previos
            a la auditoría por usuario).
        id: PK asignada por la DB.
    """

    variant_id: int
    movement_type: MovementType
    quantity_delta: Decimal
    note: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    user_id: Optional[int] = None
    id: Optional[int] = field(default=None, compare=False)

    def __post_init__(self) -> None:
        """Valida el signo del delta según el tipo y la longitud de la nota.

        Raises:
            ValueError: Si el delta es cero, tiene signo inválido o la nota es muy larga.
        """
        object.__setattr__(self, "movement_type", MovementType(self.movement_type))
        delta = to_quantity(self.quantity_delta)
        object.__setattr__(self, "quantity_delta", delta)
        if delta == Decimal("0"):
            raise ValueError("La variación de stock no puede ser cero.")
        if self.movement_type in _NEGATIVE_ONLY and delta > 0:
            raise ValueError(f"Un movimiento {self.movement_type.value} debe ser negativo.")
        if self.movement_type in _POSITIVE_ONLY and delta < 0:
            raise ValueError(f"Un movimiento {self.movement_type.value} debe ser positivo.")
        note = (self.note or "").strip() or None
        if note is not None and len(note) > 250:
            raise ValueError("La nota del movimiento no puede superar 250 caracteres.")
        object.__setattr__(self, "note", note)
