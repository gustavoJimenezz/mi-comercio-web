"""Tests del ABM de usuarios: alta con PIN hasheado, nombre único y protección del último admin."""

from typing import Optional

import bcrypt
import pytest

from backend_trade_manager.application.use_cases.errors import ConflictError
from backend_trade_manager.application.use_cases.manage_users import (
    CreateUser,
    DeactivateUser,
    UpdateUser,
)
from backend_trade_manager.domain.models.user import User, UserRole

_HASH = bcrypt.hashpw(b"1234", bcrypt.gensalt(rounds=4)).decode("utf-8")


class _InMemoryUserRepo:
    """Usuarios en memoria con asignación de id."""

    def __init__(self, users: list[User]) -> None:
        self._users = {u.id: u for u in users}

    def get_by_id(self, user_id: int) -> Optional[User]:
        return self._users.get(user_id)

    def list_all(self, include_inactive: bool = False) -> list[User]:
        users = sorted(self._users.values(), key=lambda u: u.name)
        return [u for u in users if include_inactive or u.is_active]

    def count_active_admins(self) -> int:
        return sum(1 for u in self._users.values() if u.is_active and u.is_admin)

    def save(self, user: User) -> User:
        if not user.id:
            user.id = max(self._users, default=0) + 1
        self._users[user.id] = user
        return user


def _repo() -> _InMemoryUserRepo:
    return _InMemoryUserRepo(
        [
            User(name="Admin", role=UserRole.ADMIN, pin_hash=_HASH, id=1),
            User(name="Ana", role=UserRole.OPERATOR, pin_hash=_HASH, id=2),
        ]
    )


def test_user_crud_rules() -> None:
    """Alta con PIN verificable, nombre repetido rechazado, último admin protegido
    y cambio de PIN que destraba el bloqueo por intentos."""
    repo = _repo()

    created = CreateUser(repo).execute("  Beto ", UserRole.OPERATOR, "4821", 30)
    assert created.id == 3 and created.name == "Beto" and created.idle_timeout_minutes == 30
    assert bcrypt.checkpw(b"4821", created.pin_hash.encode("utf-8"))

    with pytest.raises(ValueError, match="Ya existe"):
        CreateUser(repo).execute("ana", UserRole.OPERATOR, "1111")
    with pytest.raises(ValueError, match="4 dígitos"):
        CreateUser(repo).execute("Carla", UserRole.OPERATOR, "12a4")

    # Un admin no puede darse de baja ni quitarse el rol; el único admin tampoco puede perderlo.
    with pytest.raises(ConflictError):
        DeactivateUser(repo).execute(1, acting_user_id=1)
    UpdateUser(repo).execute(2, acting_user_id=1, role=UserRole.ADMIN)
    with pytest.raises(ConflictError):
        UpdateUser(repo).execute(2, acting_user_id=2, role=UserRole.OPERATOR)
    DeactivateUser(repo).execute(2, acting_user_id=1)
    with pytest.raises(ConflictError, match="último"):
        UpdateUser(repo).execute(1, acting_user_id=3, role=UserRole.OPERATOR)

    # Cambiar el PIN limpia el bloqueo por intentos.
    beto = repo.get_by_id(3)
    assert beto is not None
    beto.failed_pin_attempts = 3
    UpdateUser(repo).execute(3, acting_user_id=1, pin="9999")
    assert beto.failed_pin_attempts == 0
    assert bcrypt.checkpw(b"9999", beto.pin_hash.encode("utf-8"))
