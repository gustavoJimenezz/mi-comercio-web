"""Read models de rentabilidad: ganancia de una caja o de un día.

La ganancia bruta es ventas − costo de mercadería (``cost_at_sale``). La
ganancia neta descuenta además los gastos del período (movimientos de caja
de tipo ``EXPENSE``). Los retiros y pagos a proveedor no la afectan.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable

_CENTS = Decimal("0.01")
_ZERO = Decimal("0.00")


@dataclass(frozen=True)
class ProfitSummary:
    """Rentabilidad de un período (una caja, un día o un rango).

    Attributes:
        total_sales: Suma de ``sales.total_amount`` (sin anuladas).
        total_cost: Suma de ``cost_at_sale × quantity`` (sin anuladas).
        expenses_total: Gastos del período en valor absoluto (positivo).
        sales_count: Cantidad de ventas no anuladas.

    Examples:
        >>> p = ProfitSummary(Decimal("17800"), Decimal("9750"), Decimal("300"), 1)
        >>> p.gross_profit, p.net_profit, p.margin_percent
        (Decimal('8050.00'), Decimal('7750.00'), Decimal('45.22'))
    """

    total_sales: Decimal = _ZERO
    total_cost: Decimal = _ZERO
    expenses_total: Decimal = _ZERO
    sales_count: int = 0

    @property
    def gross_profit(self) -> Decimal:
        """Ganancia bruta: ventas − costo de mercadería.

        Returns:
            Decimal a centavos.
        """
        return (self.total_sales - self.total_cost).quantize(_CENTS, rounding=ROUND_HALF_UP)

    @property
    def net_profit(self) -> Decimal:
        """Ganancia neta: ganancia bruta − gastos.

        Returns:
            Decimal a centavos.
        """
        return (self.gross_profit - self.expenses_total).quantize(_CENTS, rounding=ROUND_HALF_UP)

    @property
    def margin_percent(self) -> Decimal:
        """Margen bruto sobre la venta: ganancia bruta / ventas × 100.

        Returns:
            Decimal a centavos; ``0.00`` si no hubo ventas.
        """
        if self.total_sales <= 0:
            return _ZERO
        return (self.gross_profit / self.total_sales * 100).quantize(_CENTS, rounding=ROUND_HALF_UP)

    @classmethod
    def combine(cls, summaries: Iterable["ProfitSummary"]) -> "ProfitSummary":
        """Suma varios resúmenes en uno (ej: total de un rango de días).

        Args:
            summaries: Resúmenes a sumar.

        Returns:
            ProfitSummary con los totales acumulados.
        """
        items = list(summaries)
        return cls(
            total_sales=sum((s.total_sales for s in items), _ZERO),
            total_cost=sum((s.total_cost for s in items), _ZERO),
            expenses_total=sum((s.expenses_total for s in items), _ZERO),
            sales_count=sum(s.sales_count for s in items),
        )


@dataclass(frozen=True)
class DailyProfit:
    """Rentabilidad de un día calendario.

    Attributes:
        day: Fecha local (de la venta o del gasto).
        profit: Rentabilidad del día.
    """

    day: date
    profit: ProfitSummary
