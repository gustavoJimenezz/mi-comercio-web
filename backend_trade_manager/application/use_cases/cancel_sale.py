"""Caso de uso: anular una venta de la caja abierta y reponer el stock.

Solo se anulan ventas de la sesión de caja abierta: así la anulación se
refleja en su cierre y el historial de cajas cerradas queda inmutable.
"""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from backend_trade_manager.application.use_cases.errors import ConflictError, NotFoundError
from backend_trade_manager.domain.ports.cash_repository import CashCloseRepository
from backend_trade_manager.domain.ports.sale_repository import SaleRepository


class CancelSale:
    """Anula una venta (soft delete) y registra movimientos SALE_CANCEL.

    Args:
        sale_repo: Persistencia de ventas.
        cash_repo: Repositorio de sesiones de caja (para validar que esté abierta).
    """

    def __init__(self, sale_repo: SaleRepository, cash_repo: CashCloseRepository) -> None:
        self._sale_repo = sale_repo
        self._cash_repo = cash_repo

    def execute(
        self, sale_id: UUID, *, user_id: int, authorized_by_user_id: Optional[int] = None
    ) -> None:
        """Anula la venta indicada.

        Bloquea la caja abierta (``FOR UPDATE``) hasta el commit de la anulación,
        para que no pueda cerrarse en medio.

        Args:
            sale_id: UUID de la venta.
            user_id: Usuario que anula.
            authorized_by_user_id: Administrador que autorizó la anulación
                (None si quien anula es admin).

        Raises:
            NotFoundError: Si la venta no existe.
            ConflictError: Si ya estaba anulada o no pertenece a la caja abierta.
        """
        sale = self._sale_repo.get_by_id(sale_id)
        if sale is None:
            raise NotFoundError(f"Venta {sale_id} no encontrada.")
        if sale.is_cancelled:
            raise ConflictError(f"La venta {sale_id} ya está anulada.")
        open_close = self._cash_repo.get_open(lock=True)
        if open_close is None or open_close.id != sale.cash_close_id:
            raise ConflictError(
                "Solo se pueden anular ventas de la caja abierta: esta venta es de una caja cerrada."
            )
        try:
            self._sale_repo.cancel(sale_id, user_id, authorized_by_user_id)
        except ValueError as exc:
            # Carrera: otra terminal la anuló entre la lectura y el bloqueo.
            raise ConflictError(str(exc)) from exc
