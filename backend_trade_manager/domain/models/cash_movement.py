"""Entidad de dominio CashMovement (Movimiento de caja).

Registra cada movimiento manual de efectivo dentro de una sesión de caja.
Ingresos se expresan con monto positivo, egresos con monto negativo.

Las ventas generan su propio rastro en ``sales``. Los movimientos manuales
se registran aquí para el cuadre del arqueo diario. El tipo del movimiento
decide si afecta la ganancia: solo ``EXPENSE`` la reduce.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Optional


class CashMovementType(str, Enum):
    """Tipo de movimiento manual de caja.

    Attributes:
        INCOME: Ingreso de efectivo (ej: reposición de cambio). Monto positivo.
        EXPENSE: Gasto del comercio (luz, flete, bolsas). Monto negativo;
            es el único tipo que se descuenta de la ganancia.
        WITHDRAWAL: Retiro de efectivo del dueño. Monto negativo; no es pérdida.
        SUPPLIER_PAYMENT: Pago a proveedor por mercadería. Monto negativo; no
            reduce la ganancia porque la mercadería ya cuenta como costo al venderse.
    """

    INCOME = "INCOME"
    EXPENSE = "EXPENSE"
    WITHDRAWAL = "WITHDRAWAL"
    SUPPLIER_PAYMENT = "SUPPLIER_PAYMENT"

    @property
    def is_income(self) -> bool:
        """Indica si el tipo corresponde a un ingreso (monto positivo).

        Returns:
            True solo para ``INCOME``.
        """
        return self is CashMovementType.INCOME

    @property
    def requires_supervisor(self) -> bool:
        """Indica si un operador necesita autorización de un admin para registrarlo.

        Returns:
            True para los egresos (sacan efectivo del cajón).
        """
        return not self.is_income


@dataclass
class CashMovement:
    """Movimiento manual de efectivo dentro de un arqueo de caja.

    Se usa para registrar ingresos o egresos que no provienen de una venta
    directa, como gastos, pagos a proveedores, reposición de cambio o retiros.

    El signo del monto determina la dirección y debe coincidir con el tipo:
    - Positivo: ingreso (``INCOME``).
    - Negativo: egreso (``EXPENSE``, ``WITHDRAWAL``, ``SUPPLIER_PAYMENT``).

    Attributes:
        cash_close_id: FK al arqueo de caja al que pertenece este movimiento.
        movement_type: Tipo del movimiento.
        amount: Monto del movimiento (positivo = ingreso, negativo = egreso).
        description: Texto libre que describe el movimiento.
        created_at: Momento exacto del registro.
        user_id: Usuario que registró el movimiento.
        authorized_by_user_id: Administrador que autorizó el egreso (None si
            lo registró un admin o no requería autorización).
        id: PK asignada por la DB (None antes de persistir).

    Examples:
        >>> from decimal import Decimal
        >>> from datetime import datetime
        >>> gasto = CashMovement(
        ...     cash_close_id=1,
        ...     movement_type=CashMovementType.EXPENSE,
        ...     amount=Decimal("-2000.00"),
        ...     description="Flete",
        ...     created_at=datetime.now(),
        ... )
        >>> gasto.is_expense
        True
    """

    cash_close_id: int
    movement_type: CashMovementType
    amount: Decimal
    description: str
    created_at: datetime
    user_id: Optional[int] = None
    authorized_by_user_id: Optional[int] = None
    id: Optional[int] = field(default=None, compare=False)

    def __post_init__(self) -> None:
        """Valida invariantes del movimiento.

        Raises:
            ValueError: Si el monto es cero, la descripción está vacía o el
                signo del monto no coincide con el tipo.
        """
        self.movement_type = CashMovementType(self.movement_type)
        if self.amount == Decimal("0"):
            raise ValueError("El monto del movimiento no puede ser cero.")
        if not self.description.strip():
            raise ValueError("La descripción del movimiento no puede estar vacía.")
        if self.movement_type.is_income and self.amount < Decimal("0"):
            raise ValueError("Un ingreso (INCOME) debe tener monto positivo.")
        if not self.movement_type.is_income and self.amount > Decimal("0"):
            raise ValueError(
                f"Un egreso ({self.movement_type.value}) debe tener monto negativo."
            )

    @property
    def is_income(self) -> bool:
        """Retorna True si el movimiento es un ingreso (monto positivo)."""
        return self.amount > Decimal("0")

    @property
    def is_expense(self) -> bool:
        """Retorna True si el movimiento es un gasto que reduce la ganancia."""
        return self.movement_type is CashMovementType.EXPENSE
