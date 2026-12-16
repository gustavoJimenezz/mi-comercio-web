"""Adaptador MariaDB de ``PaymentMethodRepository`` (ORM imperativo)."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend_trade_manager.domain.models.payment_method import PaymentMethod
from backend_trade_manager.domain.ports.payment_method_repository import PaymentMethodRepository


class MariadbPaymentMethodRepository:
    """Persistencia de medios de pago. No hace commit (lo hace el caller).

    Args:
        session: Sesión SQLAlchemy activa.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, payment_method_id: int) -> Optional[PaymentMethod]:
        """Busca un medio de pago por PK.

        Args:
            payment_method_id: PK.

        Returns:
            PaymentMethod o None.
        """
        return self._session.get(PaymentMethod, payment_method_id)

    def get_by_code(self, code: str) -> Optional[PaymentMethod]:
        """Busca un medio de pago por código (case-insensitive).

        Args:
            code: Código.

        Returns:
            PaymentMethod o None.
        """
        stmt = select(PaymentMethod).where(PaymentMethod.code == code.strip().upper())
        return self._session.execute(stmt).scalars().first()

    def list_all(self, include_inactive: bool = False) -> list[PaymentMethod]:
        """Lista los medios de pago ordenados por id.

        Args:
            include_inactive: Si True, incluye los deshabilitados.

        Returns:
            Lista de PaymentMethod.
        """
        stmt = select(PaymentMethod).order_by(PaymentMethod.id)
        if not include_inactive:
            stmt = stmt.where(PaymentMethod.is_active.is_(True))
        return list(self._session.execute(stmt).scalars().all())

    def save(self, payment_method: PaymentMethod) -> PaymentMethod:
        """Persiste (INSERT o UPDATE) un medio de pago.

        Args:
            payment_method: Entidad a persistir.

        Returns:
            Entidad con id asignado.

        Raises:
            ValueError: Si el código ya existe.
        """
        try:
            self._session.add(payment_method)
            self._session.flush()
        except IntegrityError as exc:
            self._session.rollback()
            raise ValueError(
                f"Ya existe un medio de pago con el código '{payment_method.code}'."
            ) from exc
        return payment_method


_: PaymentMethodRepository = MariadbPaymentMethodRepository.__new__(
    MariadbPaymentMethodRepository
)
