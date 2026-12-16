"""Tests de anulación de ventas: solo se anulan ventas de la caja abierta y
queda registrado quién anuló."""

from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID, uuid4

import pytest

from backend_trade_manager.application.use_cases.cancel_sale import CancelSale
from backend_trade_manager.application.use_cases.errors import ConflictError
from backend_trade_manager.domain.models.cash_close import CashClose
from backend_trade_manager.domain.models.sale import Sale


class _InMemorySaleRepo:
    """Ventas en memoria; ``cancel`` registra los ids anulados y quién anuló."""

    def __init__(self, sales: list[Sale]) -> None:
        self._sales = {s.id: s for s in sales}
        self.cancelled: list[tuple[UUID, int, Optional[int]]] = []

    def get_by_id(self, sale_id: UUID) -> Optional[Sale]:
        return self._sales.get(sale_id)

    def cancel(self, sale_id: UUID, user_id: int, authorized_by_user_id: Optional[int] = None) -> None:
        self.cancelled.append((sale_id, user_id, authorized_by_user_id))


class _InMemoryCashRepo:
    """Devuelve una caja abierta fija."""

    def __init__(self, open_close: Optional[CashClose]) -> None:
        self._open = open_close

    def get_open(self, lock: bool = False) -> Optional[CashClose]:
        return self._open


def _sale(cash_close_id: int) -> Sale:
    """Venta de historial (con snapshot) de la caja indicada."""
    return Sale(
        cash_close_id=cash_close_id,
        id=uuid4(),
        timestamp=datetime(2026, 12, 12, 10, 0),
        total_snapshot=Decimal("1500.00"),
    )


def test_cancel_only_sales_of_open_cash_close() -> None:
    """Una venta de caja cerrada da conflicto; una de la caja abierta se anula
    y la anulación queda a nombre del usuario que la hizo y de quien la autorizó."""
    open_close = CashClose(user_id=1, opened_at=datetime(2026, 12, 12, 8, 0), opening_amount=Decimal("0"), id=2)
    old_sale, current_sale = _sale(cash_close_id=1), _sale(cash_close_id=2)
    sale_repo = _InMemorySaleRepo([old_sale, current_sale])
    use_case = CancelSale(sale_repo, _InMemoryCashRepo(open_close))

    with pytest.raises(ConflictError):
        use_case.execute(old_sale.id, user_id=7)
    use_case.execute(current_sale.id, user_id=7, authorized_by_user_id=1)

    assert sale_repo.cancelled == [(current_sale.id, 7, 1)]
    with pytest.raises(ConflictError):
        CancelSale(sale_repo, _InMemoryCashRepo(None)).execute(current_sale.id, user_id=7)
