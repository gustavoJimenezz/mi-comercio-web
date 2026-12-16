"""Tests de verificación de PIN: bloqueo por intentos y autorización de supervisor."""

from datetime import datetime, timedelta
from typing import Optional

import bcrypt
import pytest

from backend_trade_manager.application.use_cases.authenticate_user import (
    AuthenticationError,
    NotAdminError,
    PinLockedError,
    VerifyUserPin,
)
from backend_trade_manager.application.use_cases.authorize_supervisor import (
    AuthorizeSupervisor,
    SupervisorRequiredError,
)
from backend_trade_manager.domain.models.user import MAX_FAILED_PIN_ATTEMPTS, User, UserRole

# bcrypt con costo mínimo: los tests no necesitan un hash lento.
_HASH_1234 = bcrypt.hashpw(b"1234", bcrypt.gensalt(rounds=4)).decode("utf-8")


class _InMemoryUserRepo:
    """Usuarios en memoria."""

    def __init__(self, users: list[User]) -> None:
        self._users = {u.id: u for u in users}

    def get_by_id(self, user_id: int) -> Optional[User]:
        return self._users.get(user_id)

    def save(self, user: User) -> User:
        self._users[user.id] = user
        return user


class _Clock:
    """Reloj controlable."""

    def __init__(self) -> None:
        self.now = datetime(2026, 12, 14, 10, 0)

    def __call__(self) -> datetime:
        return self.now


def _users() -> list[User]:
    return [
        User(name="Admin", role=UserRole.ADMIN, pin_hash=_HASH_1234, id=1),
        User(name="Cajero", role=UserRole.OPERATOR, pin_hash=_HASH_1234, id=2),
    ]


def test_pin_lockout_after_max_failed_attempts() -> None:
    """Tras el máximo de fallos rechaza incluso el PIN correcto hasta que vence el bloqueo,
    y un acierto posterior limpia el contador."""
    clock = _Clock()
    verify = VerifyUserPin(_InMemoryUserRepo(_users()), clock=clock)

    for _ in range(MAX_FAILED_PIN_ATTEMPTS - 1):
        with pytest.raises(AuthenticationError) as exc:
            verify.execute(2, "0000")
        assert not isinstance(exc.value, PinLockedError)
    with pytest.raises(PinLockedError):
        verify.execute(2, "0000")
    with pytest.raises(PinLockedError):
        verify.execute(2, "1234")

    clock.now += timedelta(minutes=5)
    user = verify.execute(2, "1234")
    assert user.failed_pin_attempts == 0 and user.pin_locked_until is None


def test_supervisor_authorization() -> None:
    """Un admin no necesita supervisor; un operador necesita el PIN de un admin."""
    authorize = AuthorizeSupervisor(VerifyUserPin(_InMemoryUserRepo(_users())))

    assert authorize.execute(operator_is_admin=True, supervisor_user_id=None, supervisor_pin=None) is None
    with pytest.raises(SupervisorRequiredError):
        authorize.execute(operator_is_admin=False, supervisor_user_id=None, supervisor_pin=None)
    with pytest.raises(NotAdminError):
        authorize.execute(operator_is_admin=False, supervisor_user_id=2, supervisor_pin="1234")
    with pytest.raises(AuthenticationError):
        authorize.execute(operator_is_admin=False, supervisor_user_id=1, supervisor_pin="9999")
    assert authorize.execute(operator_is_admin=False, supervisor_user_id=1, supervisor_pin="1234") == 1
