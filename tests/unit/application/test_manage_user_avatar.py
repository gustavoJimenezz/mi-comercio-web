"""Tests del avatar de usuario: validación por firma, reemplazo y borrado de archivos."""

from pathlib import Path
from typing import Optional

import pytest

from backend_trade_manager.application.use_cases.manage_user_avatar import (
    MAX_AVATAR_BYTES,
    RemoveUserAvatar,
    SetUserAvatar,
)
from backend_trade_manager.domain.models.user import User, UserRole
from backend_trade_manager.infrastructure.storage.local_avatar_storage import LocalAvatarStorage

_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
_WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"\x00" * 32


class _InMemoryUserRepo:
    """Un único usuario en memoria."""

    def __init__(self, user: User) -> None:
        self._user = user

    def get_by_id(self, user_id: int) -> Optional[User]:
        return self._user if user_id == self._user.id else None

    def save(self, user: User) -> User:
        self._user = user
        return user


def test_set_replace_and_remove_avatar(tmp_path: Path) -> None:
    """Rechaza lo que no es imagen, reemplaza borrando el archivo anterior y quita el avatar."""
    storage = LocalAvatarStorage(tmp_path)
    repo = _InMemoryUserRepo(User(name="Ana", role=UserRole.OPERATOR, pin_hash="x", id=1))

    with pytest.raises(ValueError, match="no soportado"):
        SetUserAvatar(repo, storage).execute(1, b"<svg onload=alert(1)>")
    with pytest.raises(ValueError, match="supera"):
        SetUserAvatar(repo, storage).execute(1, _PNG + b"\x00" * MAX_AVATAR_BYTES)

    first = SetUserAvatar(repo, storage).execute(1, _PNG).avatar_filename
    assert first is not None and first.endswith(".png") and storage.resolve(first) is not None

    second = SetUserAvatar(repo, storage).execute(1, _WEBP).avatar_filename
    assert second is not None and second.endswith(".webp") and second != first
    assert storage.resolve(first) is None  # el anterior se borró
    assert storage.resolve("../../etc/passwd") is None

    assert RemoveUserAvatar(repo, storage).execute(1).avatar_filename is None
    assert list(tmp_path.iterdir()) == []
