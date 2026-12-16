"""Caso de uso: listar sesiones de caja (con resumen) por rango de fechas."""

from __future__ import annotations

from datetime import date

from backend_trade_manager.domain.models.cash_close import CashCloseSummary
from backend_trade_manager.domain.ports.cash_repository import CashReportRepository


class ListCashCloses:
    """Lista las sesiones de caja abiertas dentro de un rango de fechas.

    Args:
        report_repo: Repositorio de reportes de caja.
    """

    def __init__(self, report_repo: CashReportRepository) -> None:
        self._repo = report_repo

    def execute(self, start: date, end: date) -> list[CashCloseSummary]:
        """Retorna los resúmenes del rango.

        Args:
            start: Fecha inicial (inclusiva).
            end: Fecha final (inclusiva).

        Returns:
            Resúmenes ordenados por apertura descendente.

        Raises:
            ValueError: Si ``start`` es posterior a ``end``.
        """
        if start > end:
            raise ValueError("La fecha de inicio no puede ser posterior a la fecha de fin.")
        return self._repo.list_summaries(start, end)
