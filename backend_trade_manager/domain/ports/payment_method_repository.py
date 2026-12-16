"""Puerto de salida: persistencia de medios de pago configurables."""

from __future__ import annotations

from typing import Optional, Protocol, runtime_checkable

from backend_trade_manager.domain.models.payment_method import PaymentMethod


@runtime_checkable
class PaymentMethodRepository(Protocol):
    """Puerto de persistencia de ``PaymentMethod``."""

    def get_by_id(self, payment_method_id: int) -> Optional[PaymentMethod]:
        """Busca un medio de pago por PK.

        Args:
            payment_method_id: PK del medio.

        Returns:
            PaymentMethod o None.
        """
        ...

    def get_by_code(self, code: str) -> Optional[PaymentMethod]:
        """Busca un medio de pago por código.

        Args:
            code: Código (ej: ``CASH``).

        Returns:
            PaymentMethod o None.
        """
        ...

    def list_all(self, include_inactive: bool = False) -> list[PaymentMethod]:
        """Lista los medios de pago.

        Args:
            include_inactive: Si True, incluye los deshabilitados.

        Returns:
            Lista ordenada por id.
        """
        ...

    def save(self, payment_method: PaymentMethod) -> PaymentMethod:
        """Persiste (INSERT o UPDATE) un medio de pago.

        Args:
            payment_method: Entidad a persistir.

        Returns:
            Entidad con id asignado.

        Raises:
            ValueError: Si el código ya existe.
        """
        ...
