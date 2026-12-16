"""Caso de uso: verificar el PIN de un usuario, con bloqueo por intentos fallidos.

Lo usan el login, el desbloqueo de pantalla y la autorización de supervisor.
Tras ``MAX_FAILED_PIN_ATTEMPTS`` fallos seguidos el usuario queda bloqueado
durante ``PIN_LOCKOUT``: así un PIN de 4 dígitos no se puede adivinar por
fuerza bruta desde un equipo autorizado.
"""

from __future__ import annotations

from datetime import datetime
from typing import Callable

import bcrypt

from backend_trade_manager.domain.models.user import User
from backend_trade_manager.domain.ports.user_repository import UserRepository


class AuthenticationError(Exception):
    """El usuario no existe, está inactivo o el PIN es incorrecto.

    El mensaje es el mismo en todos los casos para no revelar cuál falló.
    """

    def __init__(self, message: str = "Usuario o PIN incorrecto.") -> None:
        super().__init__(message)


class PinLockedError(AuthenticationError):
    """El usuario está bloqueado temporalmente por exceso de intentos."""

    def __init__(self, locked_until: datetime) -> None:
        super().__init__(
            "Demasiados intentos fallidos. Probá de nuevo a las "
            f"{locked_until.strftime('%H:%M')}."
        )
        self.locked_until = locked_until


class NotAdminError(Exception):
    """Se pidió el PIN de un administrador y el usuario no lo es."""

    def __init__(self) -> None:
        super().__init__("Solo un administrador puede autorizar esta acción.")


class VerifyUserPin:
    """Verifica el PIN de un usuario activo y lleva la cuenta de fallos.

    Args:
        user_repository: Repositorio de usuarios.
        clock: Fuente de la hora actual (inyectable para tests).
    """

    def __init__(
        self,
        user_repository: UserRepository,
        clock: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._repo = user_repository
        self._clock = clock

    def execute(self, user_id: int, pin: str, *, admin_only: bool = False) -> User:
        """Verifica el PIN contra el hash bcrypt del usuario.

        Un usuario bloqueado se rechaza sin comparar el PIN, así los intentos
        durante el bloqueo no sirven para adivinarlo.

        Args:
            user_id: Usuario que intenta autenticarse.
            pin: PIN en texto plano.
            admin_only: Si es True, rechaza a quien no sea admin antes de
                comparar el PIN (así no sirve para probar PINs de operadores).

        Returns:
            El User autenticado (con el contador de fallos en cero).

        Raises:
            NotAdminError: Si ``admin_only`` y el usuario no es admin.
            PinLockedError: Si el usuario está bloqueado por intentos.
            AuthenticationError: Si el usuario no existe, está inactivo o el
                PIN es incorrecto.
        """
        user = self._repo.get_by_id(user_id)
        if user is None or not user.is_active:
            raise AuthenticationError()
        if admin_only and not user.is_admin:
            raise NotAdminError()
        now = self._clock()
        if user.is_pin_locked(now):
            raise PinLockedError(user.pin_locked_until)  # type: ignore[arg-type]
        if not bcrypt.checkpw(pin.encode("utf-8"), user.pin_hash.encode("utf-8")):
            user.register_failed_pin(now)
            self._repo.save(user)
            if user.is_pin_locked(now):
                raise PinLockedError(user.pin_locked_until)  # type: ignore[arg-type]
            raise AuthenticationError()
        if user.failed_pin_attempts or user.pin_locked_until is not None:
            user.register_successful_pin()
            self._repo.save(user)
        return user
