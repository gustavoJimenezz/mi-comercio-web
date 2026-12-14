"""Repositorio MariaDB para la entidad User."""

from __future__ import annotations

from typing import Iterable, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend_trade_manager.domain.models.user import User


class MariadbUserRepository:
    """Implementación MariaDB del puerto UserRepository.

    Args:
        session: Sesión SQLAlchemy activa.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, user_id: int) -> Optional[User]:
        """Retorna un usuario por su ID, o None si no existe.

        Args:
            user_id: ID del usuario a buscar.

        Returns:
            El User encontrado, o None.
        """
        return self._session.get(User, user_id)

    def get_all_active(self) -> list[User]:
        """Retorna todos los usuarios activos, ordenados por nombre.

        Returns:
            Lista de usuarios con is_active=True.
        """
        stmt = select(User).where(User.is_active.is_(True)).order_by(User.name)
        return list(self._session.scalars(stmt).all())

    def get_names(self, user_ids: Iterable[Optional[int]]) -> dict[int, str]:
        """Resuelve nombres de usuarios (activos o no) en una sola query.

        Args:
            user_ids: IDs a resolver; se ignoran los ``None`` y los repetidos.

        Returns:
            ``{user_id: name}`` solo para los IDs existentes.
        """
        ids = {uid for uid in user_ids if uid is not None}
        if not ids:
            return {}
        rows = self._session.execute(select(User.id, User.name).where(User.id.in_(ids)))
        return {row.id: row.name for row in rows}

    def save(self, user: User) -> User:
        """Persiste un usuario nuevo o actualiza uno existente.

        Args:
            user: Entidad User a persistir.

        Returns:
            El User con el id asignado tras el commit.
        """
        self._session.add(user)
        self._session.commit()
        self._session.refresh(user)
        return user
