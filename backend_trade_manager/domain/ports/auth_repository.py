"""Puertos de persistencia de la autenticación: equipos autorizados y sesiones."""

from __future__ import annotations

from datetime import datetime
from typing import Optional, Protocol

from backend_trade_manager.domain.models.device import Device
from backend_trade_manager.domain.models.user_session import UserSession


class DeviceRepository(Protocol):
    """Contrato de persistencia de equipos autorizados."""

    def get_by_id(self, device_id: int) -> Optional[Device]:
        """Retorna un equipo por PK, o None.

        Args:
            device_id: PK del equipo.

        Returns:
            Device o None.
        """
        ...

    def get_by_token_hash(self, token_hash: str) -> Optional[Device]:
        """Retorna el equipo cuyo token tiene ese hash, o None.

        Args:
            token_hash: SHA-256 del token de la cookie.

        Returns:
            Device o None.
        """
        ...

    def list_active(self) -> list[Device]:
        """Lista los equipos vigentes, el más recientemente usado primero.

        Returns:
            Equipos sin revocar.
        """
        ...

    def save(self, device: Device) -> Device:
        """Persiste un equipo nuevo o actualiza uno existente (con commit).

        Args:
            device: Equipo a persistir.

        Returns:
            El equipo con id asignado.
        """
        ...


class UserSessionRepository(Protocol):
    """Contrato de persistencia de sesiones de usuario."""

    def get_by_token_hash(self, token_hash: str) -> Optional[UserSession]:
        """Retorna la sesión cuyo token tiene ese hash, o None.

        Args:
            token_hash: SHA-256 del token de la cookie.

        Returns:
            UserSession o None.
        """
        ...

    def save(self, session: UserSession) -> UserSession:
        """Persiste una sesión nueva o actualiza una existente (con commit).

        Args:
            session: Sesión a persistir.

        Returns:
            La sesión con id asignado.
        """
        ...

    def revoke_by_device(self, device_id: int, now: datetime) -> None:
        """Cierra todas las sesiones vigentes de un equipo (con commit).

        Args:
            device_id: Equipo revocado.
            now: Momento de la revocación.
        """
        ...
