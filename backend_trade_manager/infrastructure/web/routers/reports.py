"""Router de reportes.

Endpoints:
    GET /api/reports/profit?start=&end=  — ganancia por día y total del período

La ganancia se agrupa por día calendario (fecha de la venta y del gasto),
independientemente de las cajas.
"""

from __future__ import annotations

from datetime import date as date_type

from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend_trade_manager.application.use_cases.get_profit_report import GetProfitReport
from backend_trade_manager.domain.models.profit import ProfitSummary
from backend_trade_manager.infrastructure.persistence.mariadb_cash_repository import MariadbCashRepository
from backend_trade_manager.infrastructure.web.dependencies import get_cash_repo, require_auth

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _profit_fields(profit: ProfitSummary) -> dict:
    """Serializa una rentabilidad con montos como string.

    Args:
        profit: Rentabilidad de un día o del período.

    Returns:
        Dict con ventas, costo, ganancias, gastos, margen y cantidad de ventas.
    """
    return {
        "total_sales": str(profit.total_sales),
        "total_cost": str(profit.total_cost),
        "gross_profit": str(profit.gross_profit),
        "expenses_total": str(profit.expenses_total),
        "net_profit": str(profit.net_profit),
        "margin_percent": str(profit.margin_percent),
        "sales_count": profit.sales_count,
    }


@router.get("/profit")
def get_profit_report(
    start: str = Query(..., description="Fecha inicio YYYY-MM-DD"),
    end: str = Query(..., description="Fecha fin YYYY-MM-DD"),
    cash_repo: MariadbCashRepository = Depends(get_cash_repo),
    _auth: dict = Depends(require_auth),
):
    """Ganancia por día (solo días con actividad) y total del rango.

    Raises:
        HTTPException: 400 si una fecha es inválida, ``start > end`` o el
            rango supera el máximo permitido.
    """
    try:
        report = GetProfitReport(cash_repo).execute(
            date_type.fromisoformat(start), date_type.fromisoformat(end)
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {
        "start": report.start.isoformat(),
        "end": report.end.isoformat(),
        "days": [{"date": d.day.isoformat(), **_profit_fields(d.profit)} for d in report.days],
        "totals": _profit_fields(report.totals),
    }
