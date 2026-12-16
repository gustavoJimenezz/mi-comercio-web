"""Tests del perfil propio: PIN actual obligatorio, cambios permitidos y rol intocable."""

from typing import Optional

import bcrypt
import pytest

from backend_trade_manager.application.use_cases.authenticate_user import (
    AuthenticationError,
    VerifyUserPin,
)
from backend_trade_manager.application.use_cases.manage_own_profile import UpdateOwnProfile
from backend_trade_manager.domain.models.user import User, UserRole

_HASH = bcrypt.hashpw(b"1234", bcrypt.gensalt(rounds=4)).decode("utf-8")


class _InMemoryUserRepo:
    """Usuarios en memoria."""

    def __init__(self, users: list[User]) -> None:
        self._users = {u.id: u for u in users}

    def get_by_id(self, user_id: int) -> Optional[User]:
        return self._users.get(user_id)

    def list_all(self, include_inactive: bool = False) -> list[User]:
        return [u for u in self._users.values() if include_inactive or u.is_active]

    def count_active_admins(self) -> int:
        return sum(1 for u in self._users.values() if u.is_active and u.is_admin)

    def save(self, user: User) -> User:
        self._users[user.id] = user
        return user


class _NoStorage:
    """El test no toca la foto."""

    def save(self, content: bytes, extension: str) -> str:
        raise AssertionError("no se esperaba guardar")

    def delete(self, filename: str) -> None:
        raise AssertionError("no se esperaba borrar")


def test_update_own_profile() -> None:
    """Rechaza el PIN actual incorrecto (y lo cuenta), aplica los cambios sin tocar el rol
    y no deja usar el nombre de otro usuario activo."""
    repo = _InMemoryUserRepo(
        [
            User(name="Admin", role=UserRole.ADMIN, pin_hash=_HASH, id=1),
            User(name="Ana", role=UserRole.OPERATOR, pin_hash=_HASH, id=2),
        ]
    )
    use_case = UpdateOwnProfile(repo, VerifyUserPin(repo), _NoStorage())

    with pytest.raises(AuthenticationError):
        use_case.execute(2, "9999", name="Hacker")
    ana = repo.get_by_id(2)
    assert ana is not None and ana.name == "Ana" and ana.failed_pin_attempts == 1

    updated = use_case.execute(2, "1234", name=" Ana López ", idle_timeout_minutes=45, new_pin="5678")
    assert updated.name == "Ana López" and updated.idle_timeout_minutes == 45
    assert updated.role is UserRole.OPERATOR and updated.failed_pin_attempts == 0
    assert bcrypt.checkpw(b"5678", updated.pin_hash.encode("utf-8"))

    with pytest.raises(ValueError, match="Ya existe"):
        use_case.execute(2, "5678", name="admin")
