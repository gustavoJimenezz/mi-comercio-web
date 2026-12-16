"""Puerto de salida: persistencia atómica de ventas.

La implementación garantiza que, en una sola transacción, se inserten
cabecera, ítems y pagos, se descuente el stock de cada variante y se
registren los movimientos de stock correspondientes.
"""

from __future__ import annotations

from typing import Optional, Protocol, runtime_checkable
from uuid import UUID

from backend_trade_manager.domain.models.sale import Sale


@runtime_checkable
class SaleRepository(Protocol):
    """Puerto de escritura de ventas (atómico)."""

    def save(self, sale: Sale) -> Sale:
        """Persiste la venta completa y descuenta stock (una transacción).

        Args:
            sale: Venta con ítems y pagos ya validados.

        Returns:
            Venta persistida.

        Raises:
            Exception: Si la transacción falla (rollback completo).
        """
        ...

    def get_by_id(self, sale_id: UUID) -> Optional[Sale]:
        """Carga una venta con ítems y pagos.

        Args:
            sale_id: UUID de la venta.

        Returns:
            Sale o None si no existe.
        """
        ...

    def cancel(
        self, sale_id: UUID, user_id: int, authorized_by_user_id: Optional[int] = None
    ) -> None:
        """Anula la venta, repone stock y registra movimientos SALE_CANCEL.

        Args:
            sale_id: UUID de la venta.
            user_id: Usuario que anula (queda en la venta y en los movimientos).
            authorized_by_user_id: Administrador que autorizó la anulación, si
                quien anula no es admin.

        Raises:
            ValueError: Si la venta no existe o ya está anulada.
        """
        ...
