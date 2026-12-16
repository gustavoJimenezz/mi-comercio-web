"""Entidad UserSession: sesión de un operador en un equipo autorizado.

Segunda capa de autenticación: usuario + PIN sobre un ``Device`` vigente.
La sesión vive en el servidor (se puede revocar) y la cookie solo lleva un
token aleatorio cuyo hash se guarda aquí.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

#: Duración máxima de una sesión, haya o no actividad.
SESSION_MAX_AGE = timedelta(hours=12)


@dataclass
class UserSession:
    """Sesión de un usuario iniciada con PIN.

    Attributes:
        token_hash: SHA-256 (hex) del token guardado en la cookie de sesión.
        user_id: Usuario que inició la sesión.
        device_id: Equipo donde se inició.
        created_at: Inicio de la sesión.
        last_activity_at: Última request del usuario.
        expires_at: Vencimiento absoluto.
        locked_at: Momento del bloqueo de pantalla (None = desbloqueada).
        revoked_at: Momento del cierre o revocación (None = vigente).
        id: PK asignada por la DB (None antes de persistir).
    """

    token_hash: str
    user_id: int
    device_id: int
    created_at: datetime
    last_activity_at: datetime
    expires_at: datetime
    locked_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    id: Optional[int] = None

    @classmethod
    def start(cls, token_hash: str, user_id: int, device_id: int, now: datetime) -> "UserSession":
        """Crea una sesión nueva con el vencimiento absoluto por defecto.

        Args:
            token_hash: Hash del token de la cookie.
            user_id: Usuario autenticado.
            device_id: Equipo autorizado.
            now: Momento del inicio.

        Returns:
            UserSession sin persistir.
        """
        return cls(
            token_hash=token_hash,
            user_id=user_id,
            device_id=device_id,
            created_at=now,
            last_activity_at=now,
            expires_at=now + SESSION_MAX_AGE,
        )

    def is_valid(self, now: datetime) -> bool:
        """Indica si la sesión no fue cerrada ni venció.

        Args:
            now: Momento de referencia.

        Returns:
            True si sigue vigente (aunque esté bloqueada).
        """
        return self.revoked_at is None and now < self.expires_at

    def is_locked(self, now: datetime, idle_timeout_minutes: int) -> bool:
        """Indica si la pantalla está bloqueada, explícitamente o por inactividad.

        Args:
            now: Momento de referencia.
            idle_timeout_minutes: Minutos de inactividad permitidos al usuario
                (0 o menos = sin bloqueo por inactividad).

        Returns:
            True si fue bloqueada o si pasó el tiempo de inactividad.
        """
        if self.locked_at is not None:
            return True
        if idle_timeout_minutes <= 0:
            return False
        return now - self.last_activity_at >= timedelta(minutes=idle_timeout_minutes)

    def lock(self, now: datetime) -> None:
        """Bloquea la pantalla (idempotente).

        Args:
            now: Momento del bloqueo.
        """
        if self.locked_at is None:
            self.locked_at = now

    def unlock(self, now: datetime) -> None:
        """Desbloquea la sesión y cuenta el desbloqueo como actividad.

        Args:
            now: Momento del desbloqueo.
        """
        self.locked_at = None
        self.last_activity_at = now

    def revoke(self, now: datetime) -> None:
        """Cierra la sesión (idempotente).

        Args:
            now: Momento del cierre.
        """
        if self.revoked_at is None:
            self.revoked_at = now
