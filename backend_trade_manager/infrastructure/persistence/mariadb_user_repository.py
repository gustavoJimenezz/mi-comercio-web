"""Repositorio MariaDB para la entidad User."""

from __future__ import annotations

from typing import Iterable, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend_trade_manager.domain.models.user import User, UserRole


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

    def list_all(self, include_inactive: bool = False) -> list[User]:
        """Retorna los usuarios ordenados por nombre.

        Args:
            include_inactive: Si es True, incluye los dados de baja.

        Returns:
            Lista de usuarios.
        """
        stmt = select(User).order_by(User.name)
        if not include_inactive:
            stmt = stmt.where(User.is_active.is_(True))
        return list(self._session.scalars(stmt).all())

    def count_active_admins(self) -> int:
        """Cuenta los usuarios activos con rol ADMIN.

        Returns:
            Cantidad de administradores activos.
        """
        stmt = (
            select(func.count())
            .select_from(User)
            .where(User.is_active.is_(True), User.role == UserRole.ADMIN)
        )
        return int(self._session.scalar(stmt) or 0)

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
