"""Router de sesiones de caja (arqueo).

Endpoints:
    GET  /api/cash/state                — estado de la sesión abierta
    POST /api/cash/open                 — abre una sesión (o retorna la existente)
    GET  /api/cash/profit               — rentabilidad de la sesión abierta
    POST /api/cash/close                — cierra la sesión activa
    POST /api/cash/movements            — movimiento manual (ingreso/egreso)
    GET  /api/cash/history              — sesiones por rango de fechas
    GET  /api/cash/movements/{id}       — movimientos de una sesión

Los totales se informan por medio de pago (``totals_by_payment_method``),
calculados desde ``sale_payments``; solo el código ``CASH`` suma al
efectivo esperado. La ganancia neta descuenta los movimientos ``EXPENSE``.
"""

from __future__ import annotations

from datetime import date as date_type
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend_trade_manager.application.use_cases.add_cash_movement import AddCashMovement
from backend_trade_manager.application.use_cases.close_cash_close import CloseCashClose
from backend_trade_manager.application.use_cases.errors import NoOpenCashCloseError
from backend_trade_manager.application.use_cases.get_or_open_cash_close import GetOrOpenCashClose
from backend_trade_manager.application.use_cases.list_cash_closes import ListCashCloses
from backend_trade_manager.domain.models.cash_close import CashCloseSummary
from backend_trade_manager.domain.models.cash_movement import CashMovement, CashMovementType
from backend_trade_manager.domain.models.profit import ProfitSummary
from backend_trade_manager.domain.ports.payment_method_repository import PaymentMethodRepository
from backend_trade_manager.domain.ports.user_repository import UserRepository
from backend_trade_manager.infrastructure.persistence.mariadb_cash_repository import MariadbCashRepository
from backend_trade_manager.infrastructure.web.dependencies import (
    get_cash_repo,
    get_payment_method_repo,
    get_session,
    get_user_repo,
    require_auth,
    resolve_supervisor,
)
from backend_trade_manager.infrastructure.web.schemas import SupervisorCredentials, parse_decimal

router = APIRouter(prefix="/api/cash", tags=["cash"])

_CENTS = Decimal("0.01")


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class PaymentMethodTotal(BaseModel):
    code: str
    name: str
    total: str


class CashStateResponse(BaseModel):
    id: Optional[int]
    is_open: bool
    user_id: Optional[int]
    opened_at: Optional[str]
    opening_amount: str
    totals_by_payment_method: list[PaymentMethodTotal]
    movements_total: str
    total_sales: str
    expected_cash: str


class OpenCashRequest(BaseModel):
    opening_amount: str = "0.00"


class CloseCashRequest(BaseModel):
    closing_amount: str


class AddMovementRequest(BaseModel):
    cash_close_id: int
    movement_type: CashMovementType
    amount: str  # positivo = ingreso (INCOME), negativo = egreso (resto de tipos)
    description: str
    # Obligatorio para egresos si quien los registra no es admin.
    supervisor: Optional[SupervisorCredentials] = None


class MovementResponse(BaseModel):
    id: int
    cash_close_id: int
    movement_type: CashMovementType
    amount: str
    description: str
    created_at: str
    user_name: Optional[str]
    authorized_by_name: Optional[str]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _method_totals(
    summary: CashCloseSummary, pm_repo: PaymentMethodRepository
) -> list[PaymentMethodTotal]:
    """Totales por medio: todos los medios activos + los inactivos con ventas.

    Args:
        summary: Resumen de la sesión.
        pm_repo: Repositorio de medios de pago.

    Returns:
        Lista ordenada por id de medio de pago.
    """
    totals = summary.totals_by_method
    return [
        PaymentMethodTotal(
            code=m.code,
            name=m.name,
            total=str(totals.get(m.code, Decimal("0.00"))),
        )
        for m in pm_repo.list_all(include_inactive=True)
        if m.is_active or m.code in totals
    ]


def _state(
    summary: Optional[CashCloseSummary], pm_repo: PaymentMethodRepository
) -> CashStateResponse:
    """Construye el estado de caja (vacío si no hay sesión abierta)."""
    if summary is None:
        return CashStateResponse(
            id=None,
            is_open=False,
            user_id=None,
            opened_at=None,
            opening_amount="0.00",
            totals_by_payment_method=[],
            movements_total="0.00",
            total_sales="0.00",
            expected_cash="0.00",
        )
    cc = summary.cash_close
    return CashStateResponse(
        id=cc.id,
        is_open=cc.is_open,
        user_id=cc.user_id,
        opened_at=cc.opened_at.isoformat(),
        opening_amount=str(cc.opening_amount),
        totals_by_payment_method=_method_totals(summary, pm_repo),
        movements_total=str(summary.movements_total),
        total_sales=str(summary.total_sales),
        expected_cash=str(summary.expected_cash),
    )


def _closed_profit_fields(summary: CashCloseSummary) -> dict:
    """Rentabilidad persistida al cierre de una sesión, para el historial.

    Usa ``gross_profit_estimate`` y ``total_cost_estimate`` guardados al
    cerrar, de modo que el historial no cambia aunque cambien los costos o se
    anule una venta después del cierre. Si la sesión sigue abierta, los campos
    de rentabilidad vienen en None.

    Args:
        summary: Resumen de la sesión.

    Returns:
        Dict con ``gross_profit``, ``total_cost_estimate``, ``expenses_total``,
        ``net_profit`` y ``margin_percent``.
    """
    cc = summary.cash_close
    fields: dict = {
        "gross_profit": None,
        "total_cost_estimate": None,
        "expenses_total": str(summary.expenses_total),
        "net_profit": None,
        "margin_percent": None,
    }
    if cc.gross_profit_estimate is None:
        return fields
    gross = Decimal(str(cc.gross_profit_estimate))
    revenue = summary.total_sales
    margin = (gross / revenue * 100).quantize(_CENTS, rounding=ROUND_HALF_UP) if revenue > 0 else Decimal("0.00")
    fields.update(
        gross_profit=str(gross),
        total_cost_estimate=str(cc.total_cost_estimate) if cc.total_cost_estimate is not None else None,
        net_profit=str((gross - summary.expenses_total).quantize(_CENTS, rounding=ROUND_HALF_UP)),
        margin_percent=str(margin),
    )
    return fields


def _profit_fields(profit: ProfitSummary) -> dict:
    """Campos de rentabilidad comunes a ``/profit`` y ``/close``.

    Args:
        profit: Rentabilidad calculada.

    Returns:
        Dict con montos serializados como string.
    """
    return {
        "total_cost_estimate": str(profit.total_cost),
        "gross_profit": str(profit.gross_profit),
        "expenses_total": str(profit.expenses_total),
        "net_profit": str(profit.net_profit),
        "margin_percent": str(profit.margin_percent),
        "total_sales_count": profit.sales_count,
    }


def _movement_response(m: CashMovement, users: dict[int, str]) -> MovementResponse:
    """Serializa un movimiento manual de caja.

    Args:
        m: Movimiento persistido.
        users: Nombres de usuario por id (``user_name`` y ``authorized_by_name``).

    Returns:
        MovementResponse.
    """
    return MovementResponse(
        id=m.id,
        cash_close_id=m.cash_close_id,
        movement_type=m.movement_type,
        amount=str(m.amount),
        description=m.description,
        created_at=m.created_at.isoformat(),
        user_name=users.get(m.user_id) if m.user_id is not None else None,
        authorized_by_name=(
            users.get(m.authorized_by_user_id) if m.authorized_by_user_id is not None else None
        ),
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/state", response_model=CashStateResponse)
def get_cash_state(
    cash_repo: MariadbCashRepository = Depends(get_cash_repo),
    pm_repo: PaymentMethodRepository = Depends(get_payment_method_repo),
    _auth: dict = Depends(require_auth),
):
    """Estado de la sesión abierta (``is_open=false`` si no hay ninguna)."""
    cash_close = cash_repo.get_open()
    summary = cash_repo.get_summary(cash_close) if cash_close is not None else None
    return _state(summary, pm_repo)


@router.post("/open", response_model=CashStateResponse)
def open_cash(
    body: OpenCashRequest,
    session: Session = Depends(get_session),
    cash_repo: MariadbCashRepository = Depends(get_cash_repo),
    pm_repo: PaymentMethodRepository = Depends(get_payment_method_repo),
    auth: dict = Depends(require_auth),
):
    """Abre una sesión a nombre del usuario autenticado o retorna la existente."""
    opening_amount = parse_decimal(body.opening_amount, "opening_amount")
    try:
        cash_close = GetOrOpenCashClose(cash_repo).execute(
            user_id=int(auth["user_id"]), opening_amount=opening_amount
        )
        session.commit()
    except ValueError as exc:
        session.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return _state(cash_repo.get_summary(cash_close), pm_repo)


@router.get("/profit")
def get_profit(
    cash_repo: MariadbCashRepository = Depends(get_cash_repo),
    _auth: dict = Depends(require_auth),
):
    """Rentabilidad estimada de la sesión abierta (ceros si no hay)."""
    cash_close = cash_repo.get_open()
    profit = cash_repo.get_profit_data(cash_close.id) if cash_close is not None else ProfitSummary()
    return {"total_revenue": str(profit.total_sales), **_profit_fields(profit)}


@router.post("/close")
def close_cash(
    body: CloseCashRequest,
    session: Session = Depends(get_session),
    cash_repo: MariadbCashRepository = Depends(get_cash_repo),
    pm_repo: PaymentMethodRepository = Depends(get_payment_method_repo),
    _auth: dict = Depends(require_auth),
):
    """Cierra la sesión activa; la rentabilidad se calcula en el servidor."""
    closing_amount = parse_decimal(body.closing_amount, "closing_amount")
    try:
        result = CloseCashClose(cash_repo, cash_repo).execute(closing_amount)
    except NoOpenCashCloseError as exc:
        session.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        session.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    summary, profit = result.summary, result.profit
    closed = summary.cash_close
    return {
        "id": closed.id,
        "closed_at": closed.closed_at.isoformat() if closed.closed_at else None,
        "closing_amount": str(closed.closing_amount),
        "totals_by_payment_method": [t.model_dump() for t in _method_totals(summary, pm_repo)],
        "total_sales": str(summary.total_sales),
        "expected_cash": str(summary.expected_cash),
        "cash_difference": str(summary.cash_difference) if summary.cash_difference is not None else None,
        **_profit_fields(profit),
    }


@router.post("/movements", response_model=MovementResponse)
def add_movement(
    body: AddMovementRequest,
    session: Session = Depends(get_session),
    cash_repo: MariadbCashRepository = Depends(get_cash_repo),
    user_repo: UserRepository = Depends(get_user_repo),
    auth: dict = Depends(require_auth),
):
    """Registra un movimiento manual tipado (+ ingreso, − egreso).

    Los egresos (WITHDRAWAL, EXPENSE, SUPPLIER_PAYMENT) de un operador
    necesitan la autorización de un admin (``supervisor``).

    Raises:
        HTTPException 401/403/429: Falta la autorización o es inválida.
    """
    amount = parse_decimal(body.amount, "amount")
    cash_close = cash_repo.get_by_id(body.cash_close_id)
    if cash_close is None:
        raise HTTPException(status_code=404, detail="Sesión de caja no encontrada.")
    if not cash_close.is_open:
        raise HTTPException(status_code=409, detail="La sesión de caja está cerrada.")
    authorized_by = (
        resolve_supervisor(auth, body.supervisor, user_repo)
        if body.movement_type.requires_supervisor
        else None
    )
    try:
        movement = AddCashMovement(cash_repo).execute(
            cash_close_id=body.cash_close_id,
            movement_type=body.movement_type,
            amount=amount,
            description=body.description,
            user_id=auth["user_id"],
            authorized_by_user_id=authorized_by,
        )
        session.commit()
    except ValueError as exc:
        session.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return _movement_response(movement, user_repo.get_names([auth["user_id"], authorized_by]))


@router.get("/history")
def list_cash_history(
    start: str = Query(..., description="Fecha inicio YYYY-MM-DD"),
    end: str = Query(..., description="Fecha fin YYYY-MM-DD"),
    cash_repo: MariadbCashRepository = Depends(get_cash_repo),
    pm_repo: PaymentMethodRepository = Depends(get_payment_method_repo),
    user_repo: UserRepository = Depends(get_user_repo),
    _auth: dict = Depends(require_auth),
):
    """Lista las sesiones de caja abiertas dentro del rango de fechas."""
    try:
        start_date = date_type.fromisoformat(start)
        end_date = date_type.fromisoformat(end)
        summaries = ListCashCloses(cash_repo).execute(start_date, end_date)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    users = user_repo.get_names(s.cash_close.user_id for s in summaries)
    result = []
    for s in summaries:
        cc = s.cash_close
        result.append(
            {
                "id": cc.id,
                "user_id": cc.user_id,
                "user_name": users.get(cc.user_id),
                "opened_at": cc.opened_at.isoformat(),
                "closed_at": cc.closed_at.isoformat() if cc.closed_at else None,
                "is_open": cc.is_open,
                "opening_amount": str(cc.opening_amount),
                "closing_amount": str(cc.closing_amount) if cc.closing_amount is not None else None,
                "totals_by_payment_method": [t.model_dump() for t in _method_totals(s, pm_repo)],
                "movements_total": str(s.movements_total),
                "total_sales": str(s.total_sales),
                "expected_cash": str(s.expected_cash),
                "cash_difference": str(s.cash_difference) if s.cash_difference is not None else None,
                **_closed_profit_fields(s),
            }
        )
    return result


@router.get("/movements/{cash_close_id}")
def list_movements_for_close(
    cash_close_id: int,
    cash_repo: MariadbCashRepository = Depends(get_cash_repo),
    user_repo: UserRepository = Depends(get_user_repo),
    _auth: dict = Depends(require_auth),
):
    """Lista los movimientos manuales de una sesión de caja, con quién los registró."""
    movements = cash_repo.list_by_cash_close(cash_close_id)
    users = user_repo.get_names(
        uid for m in movements for uid in (m.user_id, m.authorized_by_user_id)
    )
    return [_movement_response(m, users) for m in movements]
