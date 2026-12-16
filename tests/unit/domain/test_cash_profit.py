"""Tests de ganancia neta (gastos) y reporte de ganancia por día."""

from datetime import date, datetime
from decimal import Decimal

import pytest

from backend_trade_manager.application.use_cases.get_profit_report import GetProfitReport
from backend_trade_manager.domain.models.cash_movement import CashMovement, CashMovementType
from backend_trade_manager.domain.models.profit import DailyProfit, ProfitSummary


class _InMemoryProfitRepo:
    """Repositorio en memoria que devuelve días fijos."""

    def __init__(self, days: list[DailyProfit]) -> None:
        self._days = days

    def list_daily_profit(self, start: date, end: date) -> list[DailyProfit]:
        return [d for d in self._days if start <= d.day <= end]


def test_movement_sign_must_match_type() -> None:
    """Un egreso debe ser negativo y un ingreso positivo."""
    with pytest.raises(ValueError):
        CashMovement(1, CashMovementType.EXPENSE, Decimal("300"), "Flete", datetime.now())
    with pytest.raises(ValueError):
        CashMovement(1, CashMovementType.INCOME, Decimal("-300"), "Cambio", datetime.now())
    assert CashMovement(1, "WITHDRAWAL", Decimal("-500"), "Retiro", datetime.now()).is_expense is False


def test_profit_report_sums_days_and_subtracts_expenses() -> None:
    """El total del período suma los días y la neta descuenta solo gastos."""
    repo = _InMemoryProfitRepo(
        [
            DailyProfit(date(2026, 12, 1), ProfitSummary(Decimal("17800"), Decimal("9750"), Decimal("300"), 1)),
            DailyProfit(date(2026, 12, 2), ProfitSummary(Decimal("1000"), Decimal("600"), Decimal("0"), 2)),
        ]
    )
    report = GetProfitReport(repo).execute(date(2026, 12, 1), date(2026, 12, 31))

    assert report.days[0].profit.net_profit == Decimal("7750.00")
    assert report.days[0].profit.margin_percent == Decimal("45.22")
    assert report.totals.gross_profit == Decimal("8450.00")
    assert report.totals.net_profit == Decimal("8150.00")
    assert report.totals.sales_count == 3
    with pytest.raises(ValueError):
        GetProfitReport(repo).execute(date(2026, 12, 2), date(2026, 12, 1))
