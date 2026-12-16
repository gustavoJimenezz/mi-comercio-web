"""Casos de uso de la segunda capa: sesiones de usuario con PIN.

La sesión vive en el servidor: la cookie solo lleva un token aleatorio. Cada
request la valida contra la base, así una sesión revocada, vencida o de un
usuario desactivado deja de valer al instante, y el rol se lee siempre de
``users`` (nunca de la cookie).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable, Optional

from backend_trade_manager.application.use_cases.authenticate_user import VerifyUserPin
from backend_trade_manager.application.use_cases.authorize_device import hash_token, new_token
from backend_trade_manager.domain.models.device import Device
from backend_trade_manager.domain.models.user import User
from backend_trade_manager.domain.models.user_session import UserSession
from backend_trade_manager.domain.ports.auth_repository import UserSessionRepository
from backend_trade_manager.domain.ports.user_repository import UserRepository

#: Cada cuánto se persiste ``last_activity_at`` (evita una escritura por request).
_TOUCH_INTERVAL = timedelta(seconds=30)


@dataclass(frozen=True)
class SessionContext:
    """Sesión resuelta de un request.

    Attributes:
        session: Sesión persistida.
        user: Usuario de la sesión (activo).
        locked: Si la pantalla está bloqueada (explícitamente o por inactividad).
    """

    session: UserSession
    user: User
    locked: bool


class StartSession:
    """Inicia sesión con usuario + PIN en un equipo autorizado.

    Args:
        verify_pin: Verificador de PIN (con bloqueo por intentos).
        session_repo: Persistencia de sesiones.
        clock: Fuente de la hora actual.
    """

    def __init__(
        self,
        verify_pin: VerifyUserPin,
        session_repo: UserSessionRepository,
        clock: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._verify_pin = verify_pin
        self._sessions = session_repo
        self._clock = clock

    def execute(self, device: Device, user_id: int, pin: str) -> tuple[str, User]:
        """Verifica el PIN y crea la sesión.

        Args:
            device: Equipo autorizado desde el que se ingresa.
            user_id: Usuario elegido.
            pin: PIN ingresado.

        Returns:
            ``(token, user)``: el token va en la cookie de sesión.

        Raises:
            AuthenticationError: PIN incorrecto o usuario inexistente/inactivo.
            PinLockedError: Usuario bloqueado por intentos.
        """
        user = self._verify_pin.execute(user_id, pin)
        token, token_hash = new_token()
        self._sessions.save(UserSession.start(token_hash, user.id, device.id, self._clock()))
        return token, user


class ResolveSession:
    """Obtiene la sesión vigente de un request.

    Args:
        session_repo: Persistencia de sesiones.
        user_repo: Repositorio de usuarios.
        clock: Fuente de la hora actual.
    """

    def __init__(
        self,
        session_repo: UserSessionRepository,
        user_repo: UserRepository,
        clock: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._sessions = session_repo
        self._users = user_repo
        self._clock = clock

    def execute(self, device: Device, token: Optional[str], *, touch: bool = True) -> Optional[SessionContext]:
        """Valida el token de sesión contra la base.

        Si la sesión pasó el tiempo de inactividad del usuario, queda bloqueada
        en la base (no basta con volver a tener actividad para desbloquearla).

        Args:
            device: Equipo del request (la sesión tiene que ser de ese equipo).
            token: Valor de la cookie de sesión (None si no hay).
            touch: Si cuenta el request como actividad (solo si no está bloqueada).

        Returns:
            SessionContext, o None si no hay sesión vigente.
        """
        if not token:
            return None
        session = self._sessions.get_by_token_hash(hash_token(token))
        now = self._clock()
        if session is None or session.device_id != device.id or not session.is_valid(now):
            return None
        user = self._users.get_by_id(session.user_id)
        if user is None or not user.is_active:
            return None

        locked = session.is_locked(now, user.idle_timeout_minutes)
        if locked and session.locked_at is None:
            session.lock(now)
            self._sessions.save(session)
        elif not locked and touch and now - session.last_activity_at >= _TOUCH_INTERVAL:
            session.last_activity_at = now
            self._sessions.save(session)
        return SessionContext(session=session, user=user, locked=locked)


class LockSession:
    """Bloquea la pantalla de la sesión (la sesión sigue vigente).

    Args:
        session_repo: Persistencia de sesiones.
        clock: Fuente de la hora actual.
    """

    def __init__(
        self,
        session_repo: UserSessionRepository,
        clock: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._sessions = session_repo
        self._clock = clock

    def execute(self, session: UserSession) -> None:
        """Marca la sesión como bloqueada (idempotente).

        Args:
            session: Sesión vigente.
        """
        if session.locked_at is None:
            session.lock(self._clock())
            self._sessions.save(session)


class UnlockSession:
    """Desbloquea la sesión con el PIN de su propio usuario.

    Args:
        verify_pin: Verificador de PIN (con bloqueo por intentos).
        session_repo: Persistencia de sesiones.
        clock: Fuente de la hora actual.
    """

    def __init__(
        self,
        verify_pin: VerifyUserPin,
        session_repo: UserSessionRepository,
        clock: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._verify_pin = verify_pin
        self._sessions = session_repo
        self._clock = clock

    def execute(self, session: UserSession, pin: str) -> User:
        """Verifica el PIN del usuario de la sesión y la desbloquea.

        Args:
            session: Sesión vigente (bloqueada o no).
            pin: PIN ingresado.

        Returns:
            El usuario de la sesión.

        Raises:
            AuthenticationError: PIN incorrecto.
            PinLockedError: Usuario bloqueado por intentos.
        """
        user = self._verify_pin.execute(session.user_id, pin)
        session.unlock(self._clock())
        self._sessions.save(session)
        return user


class EndSession:
    """Cierra la sesión (logout).

    Args:
        session_repo: Persistencia de sesiones.
        clock: Fuente de la hora actual.
    """

    def __init__(
        self,
        session_repo: UserSessionRepository,
        clock: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._sessions = session_repo
        self._clock = clock

    def execute(self, token: Optional[str]) -> None:
        """Revoca la sesión del token, si existe (idempotente).

        Args:
            token: Valor de la cookie de sesión.
        """
        if not token:
            return
        session = self._sessions.get_by_token_hash(hash_token(token))
        if session is not None and session.revoked_at is None:
            session.revoke(self._clock())
            self._sessions.save(session)
