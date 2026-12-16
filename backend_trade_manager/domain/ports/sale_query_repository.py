"""Puerto de salida: consultas de historial de ventas (lado query)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Protocol, runtime_checkable
from uuid import UUID

from backend_trade_manager.domain.models.sale import Sale


@runtime_checkable
class SaleQueryRepository(Protocol):
    """Puerto de consulta de ventas para historial y reportes."""

    def list_by_date_range(self, start: datetime, end: datetime) -> list[Sale]:
        """Lista ventas en ``[start, end)`` con sus pagos (sin ítems).

        Args:
            start: Inicio (inclusivo).
            end: Fin (exclusivo).

        Returns:
            Ventas ordenadas por timestamp descendente.
        """
        ...

    def get_daily_totals(self, day: date) -> dict[str, Decimal]:
        """Totales cobrados del día por código de medio de pago (sin anuladas).

        Args:
            day: Fecha.

        Returns:
            ``{payment_method_code: total}``.
        """
        ...

    def get_sale_items_detail(self, sale_id: UUID) -> list[dict]:
        """Detalle de ítems con nombre de producto/variante.

        Args:
            sale_id: UUID de la venta.

        Returns:
            Lista de dicts con ``variant_id``, ``product_name``, ``label``,
            ``unit``, ``quantity``, ``price_at_sale``, ``subtotal``.
        """
        ...
