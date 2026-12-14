"""Puerto de persistencia para la entidad User."""

from __future__ import annotations

from typing import Iterable, Optional, Protocol

from backend_trade_manager.domain.models.user import User


class UserRepository(Protocol):
    """Define el contrato de persistencia para usuarios del POS."""

    def get_by_id(self, user_id: int) -> Optional[User]:
        """Retorna un usuario por su ID, o None si no existe.

        Args:
            user_id: ID del usuario a buscar.

        Returns:
            El User encontrado, o None.
        """
        ...

    def get_all_active(self) -> list[User]:
        """Retorna todos los usuarios con is_active=True, ordenados por nombre.

        Returns:
            Lista de usuarios activos.
        """
        ...

    def get_names(self, user_ids: Iterable[Optional[int]]) -> dict[int, str]:
        """Resuelve nombres de usuarios, activos o dados de baja.

        Se usa para mostrar quién hizo cada operación del historial: un
        empleado desactivado tiene que seguir apareciendo con su nombre.

        Args:
            user_ids: IDs a resolver; se ignoran los ``None`` y los repetidos.

        Returns:
            ``{user_id: name}`` solo para los IDs existentes.
        """
        ...

    def save(self, user: User) -> User:
        """Persiste un usuario nuevo o actualiza uno existente.

        Args:
            user: Entidad User a persistir.

        Returns:
            El User con el id asignado por la DB.
        """
        ...
