"""Caso de uso: cerrar la sesión de caja activa.

Bloquea la sesión abierta (las ventas en curso terminan antes y quedan
incluidas), calcula la rentabilidad con ``cost_at_sale`` y registra el
efectivo contado. La ganancia neta descuenta los gastos (``EXPENSE``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from backend_trade_manager.application.use_cases.errors import NoOpenCashCloseError
from backend_trade_manager.domain.models.cash_close import CashCloseSummary
from backend_trade_manager.domain.models.profit import ProfitSummary
from backend_trade_manager.domain.ports.cash_repository import CashCloseRepository, CashReportRepository


@dataclass(frozen=True)
class CloseCashResult:
    """Resultado del cierre.

    Attributes:
        summary: Resumen de la sesión cerrada.
        profit: Rentabilidad de la sesión (ventas, costo, gastos).
    """

    summary: CashCloseSummary
    profit: ProfitSummary


class CloseCashClose:
    """Cierra la sesión de caja abierta.

    Args:
        cash_repo: Repositorio de sesiones de caja.
        report_repo: Repositorio de reportes (totales y rentabilidad).
    """

    def __init__(self, cash_repo: CashCloseRepository, report_repo: CashReportRepository) -> None:
        self._cash_repo = cash_repo
        self._report_repo = report_repo

    def execute(self, closing_amount: Decimal) -> CloseCashResult:
        """Cierra la sesión abierta.

        Args:
            closing_amount: Efectivo contado físicamente.

        Returns:
            CloseCashResult con el resumen y la rentabilidad.

        Raises:
            NoOpenCashCloseError: Si no hay sesión abierta.
            ValueError: Si el monto es negativo.
        """
        cash_close = self._cash_repo.get_open(lock=True)
        if cash_close is None:
            raise NoOpenCashCloseError("No hay ninguna caja abierta para cerrar.")

        profit = self._report_repo.get_profit_data(cash_close.id)
        cash_close.close(
            closed_at=datetime.now(),
            closing_amount=closing_amount,
            gross_profit_estimate=profit.gross_profit,
            total_cost_estimate=profit.total_cost,
        )
        saved = self._cash_repo.save(cash_close)
        return CloseCashResult(summary=self._report_repo.get_summary(saved), profit=profit)
