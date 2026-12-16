"""Adaptador de infraestructura: sesiones de caja en MariaDB.

Implementa ``CashCloseRepository``, ``CashMovementRepository``,
``CashReportRepository`` y ``ProfitReportRepository``.

- ``CashClose`` se gestiona vía ORM (mapeo imperativo).
- ``CashMovement`` y los reportes usan Core SQL.
- Los totales por medio de pago se calculan desde ``sale_payments``
  (ventas no anuladas); la rentabilidad usa ``cost_at_sale``.
- Los gastos son los movimientos ``EXPENSE`` y se informan en valor absoluto.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend_trade_manager.domain.models.cash_close import CashClose, CashCloseSummary
from backend_trade_manager.domain.models.cash_movement import CashMovement, CashMovementType
from backend_trade_manager.domain.models.profit import DailyProfit, ProfitSummary
from backend_trade_manager.infrastructure.persistence.tables import (
    cash_movements_table,
    payment_methods_table,
    sale_items_table,
    sale_payments_table,
    sales_table,
)

_CENTS = Decimal("0.01")
_ZERO = Decimal("0.00")


def _money(value) -> Decimal:
    """Convierte un resultado SQL a Decimal redondeado a centavos.

    Args:
        value: Valor devuelto por la DB (Decimal, int o None).

    Returns:
        Decimal a centavos (``0.00`` si es None).
    """
    return Decimal(str(value or 0)).quantize(_CENTS, rounding=ROUND_HALF_UP)


def _day_range(start: date, end: date) -> tuple[datetime, datetime]:
    """Convierte un rango de fechas en el rango de datetimes que lo cubre.

    Args:
        start: Fecha inicial (inclusiva).
        end: Fecha final (inclusiva).

    Returns:
        ``(start 00:00:00, end 23:59:59.999999)``.
    """
    return datetime.combine(start, datetime.min.time()), datetime.combine(end, datetime.max.time())


class MariadbCashRepository:
    """Repositorio MariaDB para sesiones de caja, movimientos y reportes.

    Args:
        session: Sesión SQLAlchemy activa.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    # ------------------------------------------------------------------
    # CashCloseRepository
    # ------------------------------------------------------------------

    def get_open(self, lock: bool = False) -> Optional[CashClose]:
        """Retorna la sesión abierta (``closed_at IS NULL``).

        Args:
            lock: Si True, ``SELECT ... FOR UPDATE`` hasta el fin de la transacción.

        Returns:
            CashClose abierta o None.
        """
        stmt = (
            select(CashClose)
            .where(CashClose.closed_at.is_(None))
            .order_by(CashClose.opened_at.desc())
        )
        if lock:
            stmt = stmt.with_for_update()
        return self._session.execute(stmt).scalars().first()

    def get_by_id(self, cash_close_id: int) -> Optional[CashClose]:
        """Busca una sesión de caja por PK.

        Args:
            cash_close_id: PK.

        Returns:
            CashClose o None.
        """
        return self._session.get(CashClose, cash_close_id)

    def save(self, obj):  # type: ignore[override]
        """Persiste ``CashClose`` o ``CashMovement`` según el tipo (con commit).

        Satisface tanto ``CashCloseRepository`` como ``CashMovementRepository``.

        Args:
            obj: Instancia a persistir.

        Returns:
            La misma instancia con id asignado.

        Raises:
            TypeError: Si el tipo no es soportado.
        """
        if isinstance(obj, CashClose):
            self._session.add(obj)
            self._session.commit()
            self._session.refresh(obj)
            return obj
        if isinstance(obj, CashMovement):
            return self.save_movement(obj)
        raise TypeError(f"Tipo no soportado por save(): {type(obj)}")

    # ------------------------------------------------------------------
    # CashMovementRepository
    # ------------------------------------------------------------------

    def save_movement(self, movement: CashMovement) -> CashMovement:
        """Persiste un movimiento manual de caja (con commit).

        Args:
            movement: Movimiento a insertar.

        Returns:
            Movimiento con id asignado.
        """
        result = self._session.execute(
            cash_movements_table.insert().values(
                cash_close_id=movement.cash_close_id,
                movement_type=movement.movement_type,
                amount=movement.amount,
                description=movement.description,
                created_at=movement.created_at,
                user_id=movement.user_id,
                authorized_by_user_id=movement.authorized_by_user_id,
            )
        )
        self._session.commit()
        movement.id = result.lastrowid
        return movement

    def list_by_cash_close(self, cash_close_id: int) -> list[CashMovement]:
        """Lista los movimientos de una sesión por fecha ascendente.

        Args:
            cash_close_id: PK de la sesión.

        Returns:
            Lista de CashMovement.
        """
        rows = self._session.execute(
            cash_movements_table.select()
            .where(cash_movements_table.c.cash_close_id == cash_close_id)
            .order_by(cash_movements_table.c.created_at)
        ).fetchall()
        return [
            CashMovement(
                id=r.id,
                cash_close_id=r.cash_close_id,
                movement_type=r.movement_type,
                amount=r.amount,
                description=r.description,
                created_at=r.created_at,
                user_id=r.user_id,
                authorized_by_user_id=r.authorized_by_user_id,
            )
            for r in rows
        ]

    # ------------------------------------------------------------------
    # CashReportRepository
    # ------------------------------------------------------------------

    def _totals_by_method(self, close_ids: list[int]) -> dict[int, dict[str, Decimal]]:
        """Totales cobrados por sesión y código de medio (sin anuladas).

        Args:
            close_ids: PKs de sesiones.

        Returns:
            ``{cash_close_id: {code: total}}``.
        """
        if not close_ids:
            return {}
        rows = self._session.execute(
            select(
                sales_table.c.cash_close_id,
                payment_methods_table.c.code,
                func.sum(sale_payments_table.c.amount).label("total"),
            )
            .select_from(sale_payments_table)
            .join(sales_table, sale_payments_table.c.sale_id == sales_table.c.id)
            .join(
                payment_methods_table,
                sale_payments_table.c.payment_method_id == payment_methods_table.c.id,
            )
            .where(sales_table.c.cash_close_id.in_(close_ids))
            .where(sales_table.c.is_cancelled.is_(False))
            .group_by(sales_table.c.cash_close_id, payment_methods_table.c.code)
        ).fetchall()
        result: dict[int, dict[str, Decimal]] = defaultdict(dict)
        for r in rows:
            result[r.cash_close_id][r.code] = Decimal(str(r.total))
        return result

    def _movements_totals(self, close_ids: list[int]) -> dict[int, Decimal]:
        """Suma neta de movimientos manuales por sesión (una query).

        Args:
            close_ids: PKs de sesiones.

        Returns:
            ``{cash_close_id: suma_neta}``.
        """
        if not close_ids:
            return {}
        rows = self._session.execute(
            select(
                cash_movements_table.c.cash_close_id,
                func.sum(cash_movements_table.c.amount).label("total"),
            )
            .where(cash_movements_table.c.cash_close_id.in_(close_ids))
            .group_by(cash_movements_table.c.cash_close_id)
        ).fetchall()
        return {r.cash_close_id: Decimal(str(r.total)) for r in rows}

    def _expenses_totals(self, close_ids: list[int]) -> dict[int, Decimal]:
        """Gastos (``EXPENSE``) por sesión, en valor absoluto (una query).

        Args:
            close_ids: PKs de sesiones.

        Returns:
            ``{cash_close_id: gastos}``.
        """
        if not close_ids:
            return {}
        rows = self._session.execute(
            select(
                cash_movements_table.c.cash_close_id,
                func.sum(-cash_movements_table.c.amount).label("total"),
            )
            .where(cash_movements_table.c.cash_close_id.in_(close_ids))
            .where(cash_movements_table.c.movement_type == CashMovementType.EXPENSE)
            .group_by(cash_movements_table.c.cash_close_id)
        ).fetchall()
        return {r.cash_close_id: _money(r.total) for r in rows}

    def get_summary(self, cash_close: CashClose) -> CashCloseSummary:
        """Resumen de una sesión: totales por medio y movimientos.

        Args:
            cash_close: Sesión persistida.

        Returns:
            CashCloseSummary.
        """
        ids = [cash_close.id]
        return CashCloseSummary(
            cash_close=cash_close,
            totals_by_method=self._totals_by_method(ids).get(cash_close.id, {}),
            movements_total=self._movements_totals(ids).get(cash_close.id, _ZERO),
            expenses_total=self._expenses_totals(ids).get(cash_close.id, _ZERO),
        )

    def list_summaries(self, start: date, end: date) -> list[CashCloseSummary]:
        """Resúmenes de sesiones abiertas en ``[start, end]`` (sin N+1).

        Args:
            start: Fecha inicial (inclusiva).
            end: Fecha final (inclusiva).

        Returns:
            Resúmenes ordenados por apertura descendente.
        """
        dt_start, dt_end = _day_range(start, end)
        closes = list(
            self._session.execute(
                select(CashClose)
                .where(CashClose.opened_at.between(dt_start, dt_end))
                .order_by(CashClose.opened_at.desc())
            )
            .scalars()
            .all()
        )
        ids = [c.id for c in closes]
        totals = self._totals_by_method(ids)
        movements = self._movements_totals(ids)
        expenses = self._expenses_totals(ids)
        return [
            CashCloseSummary(
                cash_close=c,
                totals_by_method=totals.get(c.id, {}),
                movements_total=movements.get(c.id, _ZERO),
                expenses_total=expenses.get(c.id, _ZERO),
            )
            for c in closes
        ]

    def get_profit_data(self, cash_close_id: int) -> ProfitSummary:
        """Rentabilidad de la sesión con precios y costos históricos.

        El ingreso surge de ``sales.total_amount`` (redondeado por ítem) y el
        costo de ``sale_items.cost_at_sale × quantity``; se excluyen anuladas.
        Los gastos son los movimientos ``EXPENSE`` de la sesión.

        Args:
            cash_close_id: PK de la sesión.

        Returns:
            ProfitSummary.
        """
        not_cancelled = (
            sales_table.c.cash_close_id == cash_close_id,
            sales_table.c.is_cancelled.is_(False),
        )
        sales_row = self._session.execute(
            select(
                func.coalesce(func.sum(sales_table.c.total_amount), 0).label("revenue"),
                func.count(sales_table.c.id).label("sales_count"),
            ).where(*not_cancelled)
        ).fetchone()
        cost_row = self._session.execute(
            select(
                func.coalesce(
                    func.sum(sale_items_table.c.cost_at_sale * sale_items_table.c.quantity), 0
                ).label("cost"),
            )
            .select_from(sale_items_table)
            .join(sales_table, sale_items_table.c.sale_id == sales_table.c.id)
            .where(*not_cancelled)
        ).fetchone()
        return ProfitSummary(
            total_sales=_money(sales_row.revenue),
            total_cost=_money(cost_row.cost),
            expenses_total=self._expenses_totals([cash_close_id]).get(cash_close_id, _ZERO),
            sales_count=sales_row.sales_count,
        )

    # ------------------------------------------------------------------
    # ProfitReportRepository
    # ------------------------------------------------------------------

    def list_daily_profit(self, start: date, end: date) -> list[DailyProfit]:
        """Rentabilidad por día calendario (ventas por fecha de venta).

        Tres consultas agrupadas por ``DATE(...)``: ventas, costo y gastos.
        Las ventas anuladas no cuentan; los gastos se agrupan por la fecha
        del movimiento.

        Args:
            start: Fecha inicial (inclusiva).
            end: Fecha final (inclusiva).

        Returns:
            Días con ventas o gastos, en orden ascendente.
        """
        dt_start, dt_end = _day_range(start, end)
        sale_day = func.date(sales_table.c.timestamp).label("day")
        in_range = (
            sales_table.c.timestamp.between(dt_start, dt_end),
            sales_table.c.is_cancelled.is_(False),
        )
        sales_rows = self._session.execute(
            select(
                sale_day,
                func.sum(sales_table.c.total_amount).label("revenue"),
                func.count(sales_table.c.id).label("sales_count"),
            )
            .where(*in_range)
            .group_by(sale_day)
        ).fetchall()
        cost_rows = self._session.execute(
            select(
                sale_day,
                func.sum(sale_items_table.c.cost_at_sale * sale_items_table.c.quantity).label("cost"),
            )
            .select_from(sale_items_table)
            .join(sales_table, sale_items_table.c.sale_id == sales_table.c.id)
            .where(*in_range)
            .group_by(sale_day)
        ).fetchall()
        movement_day = func.date(cash_movements_table.c.created_at).label("day")
        expense_rows = self._session.execute(
            select(movement_day, func.sum(-cash_movements_table.c.amount).label("total"))
            .where(cash_movements_table.c.created_at.between(dt_start, dt_end))
            .where(cash_movements_table.c.movement_type == CashMovementType.EXPENSE)
            .group_by(movement_day)
        ).fetchall()

        sales = {r.day: r for r in sales_rows}
        costs = {r.day: r.cost for r in cost_rows}
        expenses = {r.day: r.total for r in expense_rows}
        return [
            DailyProfit(
                day=day,
                profit=ProfitSummary(
                    total_sales=_money(sales[day].revenue if day in sales else 0),
                    total_cost=_money(costs.get(day)),
                    expenses_total=_money(expenses.get(day)),
                    sales_count=sales[day].sales_count if day in sales else 0,
                ),
            )
            for day in sorted(set(sales) | set(expenses))
        ]
