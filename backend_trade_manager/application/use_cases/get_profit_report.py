"""Caso de uso: reporte de ganancia por día.

Agrupa la rentabilidad por día calendario, independientemente de las cajas:
una caja que cierra pasada la medianoche o varias cajas en un mismo día no
alteran el resultado. Devuelve además el total del período.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from backend_trade_manager.domain.models.profit import DailyProfit, ProfitSummary
from backend_trade_manager.domain.ports.cash_repository import ProfitReportRepository

MAX_RANGE_DAYS = 366


@dataclass(frozen=True)
class ProfitReport:
    """Resultado del reporte de ganancia.

    Attributes:
        start: Fecha inicial del rango.
        end: Fecha final del rango.
        days: Rentabilidad de cada día con actividad, en orden ascendente.
        totals: Suma de todos los días del rango.
    """

    start: date
    end: date
    days: list[DailyProfit]
    totals: ProfitSummary


class GetProfitReport:
    """Calcula la ganancia por día dentro de un rango de fechas.

    Args:
        report_repo: Repositorio de rentabilidad diaria.

    Examples:
        >>> report = GetProfitReport(repo).execute(date(2026, 12, 1), date(2026, 12, 31))
        >>> report.totals.net_profit
    """

    def __init__(self, report_repo: ProfitReportRepository) -> None:
        self._repo = report_repo

    def execute(self, start: date, end: date) -> ProfitReport:
        """Arma el reporte del rango.

        Args:
            start: Fecha inicial (inclusiva).
            end: Fecha final (inclusiva).

        Returns:
            ProfitReport con los días y el total del período.

        Raises:
            ValueError: Si ``start`` es posterior a ``end`` o el rango supera
                ``MAX_RANGE_DAYS`` días.
        """
        if start > end:
            raise ValueError("La fecha de inicio no puede ser posterior a la fecha de fin.")
        if (end - start).days + 1 > MAX_RANGE_DAYS:
            raise ValueError(f"El rango no puede superar {MAX_RANGE_DAYS} días.")
        days = self._repo.list_daily_profit(start, end)
        return ProfitReport(
            start=start,
            end=end,
            days=days,
            totals=ProfitSummary.combine(d.profit for d in days),
        )
