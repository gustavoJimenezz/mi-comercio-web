"""Entidad de dominio CashClose (sesión/arqueo de caja) y su resumen.

``CashClose`` registra la apertura y el cierre de una sesión de caja
operada por un usuario. Los totales de ventas ya no se acumulan en la
entidad: se calculan a partir de ``sale_payments`` y se exponen mediante
el read model ``CashCloseSummary``, lo que permite cualquier cantidad de
medios de pago configurables.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

from .payment_method import CASH_CODE

_CENTS = Decimal("0.01")


@dataclass
class CashClose:
    """Sesión de caja (apertura → cierre).

    Attributes:
        user_id: Usuario que abre y opera la caja.
        opened_at: Momento de apertura.
        opening_amount: Fondo de cambio inicial.
        closed_at: Momento de cierre (None si está abierta).
        closing_amount: Efectivo contado al cierre (None si está abierta).
        gross_profit_estimate: Ganancia bruta estimada calculada al cierre.
        total_cost_estimate: Costo de mercadería vendida calculado al cierre.
        id: PK asignada por la DB.
    """

    user_id: int
    opened_at: datetime
    opening_amount: Decimal
    closed_at: Optional[datetime] = None
    closing_amount: Optional[Decimal] = None
    gross_profit_estimate: Optional[Decimal] = field(default=None, compare=False)
    total_cost_estimate: Optional[Decimal] = field(default=None, compare=False)
    id: Optional[int] = field(default=None, compare=False)

    def __post_init__(self) -> None:
        """Valida los invariantes del arqueo.

        Raises:
            ValueError: Si los montos son negativos o el cierre es inconsistente.
        """
        if self.opening_amount < Decimal("0"):
            raise ValueError(
                f"El monto de apertura no puede ser negativo: {self.opening_amount}"
            )
        if self.closing_amount is not None and self.closing_amount < Decimal("0"):
            raise ValueError(
                f"El monto de cierre no puede ser negativo: {self.closing_amount}"
            )
        if self.closed_at is not None and self.closing_amount is None:
            raise ValueError(
                "Si se registra la hora de cierre, se debe indicar el monto de cierre."
            )
        if self.closed_at is not None and self.closed_at < self.opened_at:
            raise ValueError("La hora de cierre no puede ser anterior a la de apertura.")

    @property
    def is_open(self) -> bool:
        """Indica si la caja está abierta.

        Returns:
            True si no fue cerrada.
        """
        return self.closed_at is None

    def close(
        self,
        closed_at: datetime,
        closing_amount: Decimal,
        gross_profit_estimate: Optional[Decimal] = None,
        total_cost_estimate: Optional[Decimal] = None,
    ) -> None:
        """Cierra la sesión de caja.

        Args:
            closed_at: Momento del cierre.
            closing_amount: Efectivo contado físicamente.
            gross_profit_estimate: Ganancia bruta estimada (opcional).
            total_cost_estimate: Costo de mercadería vendida (opcional).

        Raises:
            ValueError: Si la caja ya está cerrada o los parámetros son inválidos.
        """
        if not self.is_open:
            raise ValueError("El arqueo de caja ya fue cerrado.")
        if closing_amount < Decimal("0"):
            raise ValueError(f"El monto de cierre no puede ser negativo: {closing_amount}")
        if closed_at < self.opened_at:
            raise ValueError("La hora de cierre no puede ser anterior a la de apertura.")
        self.closed_at = closed_at
        self.closing_amount = closing_amount
        if gross_profit_estimate is not None:
            self.gross_profit_estimate = gross_profit_estimate
        if total_cost_estimate is not None:
            self.total_cost_estimate = total_cost_estimate


@dataclass(frozen=True)
class CashCloseSummary:
    """Resumen calculado de una sesión de caja (read model).

    Attributes:
        cash_close: Sesión de caja resumida.
        totals_by_method: Total cobrado por código de medio de pago
            (solo ventas no anuladas).
        movements_total: Suma neta de movimientos manuales (ingresos − egresos).
        expenses_total: Gastos (movimientos ``EXPENSE``) en valor absoluto.
    """

    cash_close: CashClose
    totals_by_method: dict[str, Decimal] = field(default_factory=dict)
    movements_total: Decimal = Decimal("0.00")
    expenses_total: Decimal = Decimal("0.00")

    @property
    def total_sales(self) -> Decimal:
        """Total vendido con todos los medios de pago.

        Returns:
            Decimal a centavos.
        """
        total = sum(self.totals_by_method.values(), Decimal("0.00"))
        return total.quantize(_CENTS, rounding=ROUND_HALF_UP)

    @property
    def cash_sales(self) -> Decimal:
        """Total cobrado en efectivo.

        Returns:
            Decimal a centavos.
        """
        return self.totals_by_method.get(CASH_CODE, Decimal("0.00")).quantize(
            _CENTS, rounding=ROUND_HALF_UP
        )

    @property
    def expected_cash(self) -> Decimal:
        """Efectivo esperado: apertura + ventas en efectivo + movimientos.

        Returns:
            Decimal a centavos.
        """
        expected = self.cash_close.opening_amount + self.cash_sales + self.movements_total
        return expected.quantize(_CENTS, rounding=ROUND_HALF_UP)

    @property
    def cash_difference(self) -> Optional[Decimal]:
        """Diferencia entre lo contado y lo esperado (solo si la caja cerró).

        Returns:
            Decimal (+ sobrante, − faltante) o None si la caja está abierta.
        """
        if self.cash_close.closing_amount is None:
            return None
        diff = self.cash_close.closing_amount - self.expected_cash
        return diff.quantize(_CENTS, rounding=ROUND_HALF_UP)
