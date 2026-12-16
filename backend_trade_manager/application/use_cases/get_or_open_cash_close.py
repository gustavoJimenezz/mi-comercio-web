"""Caso de uso: obtener la caja abierta o abrir una nueva.

Si ya existe una sesión abierta, la retorna sin modificarla. Si no, abre
una nueva a nombre del usuario autenticado.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from backend_trade_manager.domain.models.cash_close import CashClose
from backend_trade_manager.domain.ports.cash_repository import CashCloseRepository


class GetOrOpenCashClose:
    """Retorna la sesión de caja abierta o abre una nueva.

    Args:
        cash_repo: Repositorio de sesiones de caja.
    """

    def __init__(self, cash_repo: CashCloseRepository) -> None:
        self._cash_repo = cash_repo

    def execute(self, user_id: int, opening_amount: Decimal = Decimal("0.00")) -> CashClose:
        """Retorna la sesión abierta o crea una.

        Args:
            user_id: Usuario que abre y opera la caja.
            opening_amount: Fondo inicial (solo si se abre una nueva).

        Returns:
            CashClose abierta.

        Raises:
            ValueError: Si ``opening_amount`` es negativo.
        """
        existing = self._cash_repo.get_open()
        if existing is not None:
            return existing
        new_close = CashClose(
            user_id=user_id,
            opened_at=datetime.now(),
            opening_amount=opening_amount,
        )
        return self._cash_repo.save(new_close)
