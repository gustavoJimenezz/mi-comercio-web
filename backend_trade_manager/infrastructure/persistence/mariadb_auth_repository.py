"""Repositorios MariaDB de autenticación: equipos autorizados y sesiones de usuario."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend_trade_manager.domain.models.device import Device
from backend_trade_manager.domain.models.user_session import UserSession


class MariadbDeviceRepository:
    """Implementación MariaDB del puerto ``DeviceRepository``.

    Args:
        session: Sesión SQLAlchemy activa.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, device_id: int) -> Optional[Device]:
        """Retorna un equipo por PK, o None.

        Args:
            device_id: PK del equipo.

        Returns:
            Device o None.
        """
        return self._session.get(Device, device_id)

    def get_by_token_hash(self, token_hash: str) -> Optional[Device]:
        """Retorna el equipo cuyo token tiene ese hash, o None.

        Args:
            token_hash: SHA-256 del token de la cookie.

        Returns:
            Device o None.
        """
        return self._session.scalars(
            select(Device).where(Device.token_hash == token_hash)  # type: ignore[arg-type]
        ).first()

    def list_active(self) -> list[Device]:
        """Lista los equipos vigentes, el más recientemente usado primero.

        Returns:
            Equipos sin revocar.
        """
        stmt = (
            select(Device)
            .where(Device.revoked_at.is_(None))  # type: ignore[attr-defined]
            .order_by(Device.last_seen_at.desc())  # type: ignore[attr-defined]
        )
        return list(self._session.scalars(stmt).all())

    def save(self, device: Device) -> Device:
        """Persiste un equipo nuevo o actualiza uno existente (con commit).

        Args:
            device: Equipo a persistir.

        Returns:
            El equipo con id asignado.
        """
        self._session.add(device)
        self._session.commit()
        return device


class MariadbUserSessionRepository:
    """Implementación MariaDB del puerto ``UserSessionRepository``.

    Args:
        session: Sesión SQLAlchemy activa.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_token_hash(self, token_hash: str) -> Optional[UserSession]:
        """Retorna la sesión cuyo token tiene ese hash, o None.

        Args:
            token_hash: SHA-256 del token de la cookie.

        Returns:
            UserSession o None.
        """
        return self._session.scalars(
            select(UserSession).where(UserSession.token_hash == token_hash)  # type: ignore[arg-type]
        ).first()

    def save(self, session: UserSession) -> UserSession:
        """Persiste una sesión nueva o actualiza una existente (con commit).

        Args:
            session: Sesión a persistir.

        Returns:
            La sesión con id asignado.
        """
        self._session.add(session)
        self._session.commit()
        return session

    def revoke_by_device(self, device_id: int, now: datetime) -> None:
        """Cierra todas las sesiones vigentes de un equipo (con commit).

        Args:
            device_id: Equipo revocado.
            now: Momento de la revocación.
        """
        self._session.execute(
            update(UserSession)
            .where(UserSession.device_id == device_id)  # type: ignore[arg-type]
            .where(UserSession.revoked_at.is_(None))  # type: ignore[attr-defined]
            .values(revoked_at=now)
        )
        self._session.commit()
