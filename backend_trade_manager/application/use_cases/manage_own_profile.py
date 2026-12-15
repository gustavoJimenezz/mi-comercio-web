"""Casos de uso del perfil propio: el usuario de la sesión edita sus datos.

Todos piden el PIN actual. El cliente lo pide una vez al abrir el panel y lo
reenvía en cada guardado; el servidor lo vuelve a verificar, así la puerta del
cliente no es la única barrera. Los fallos cuentan para el bloqueo por
intentos (``VerifyUserPin``).

Se puede cambiar el avatar, el nombre, el bloqueo de pantalla y el PIN; nunca
el rol ni el estado.
"""

from __future__ import annotations

from typing import Optional

from backend_trade_manager.application.use_cases.authenticate_user import VerifyUserPin
from backend_trade_manager.application.use_cases.manage_user_avatar import (
    RemoveUserAvatar,
    SetUserAvatar,
)
from backend_trade_manager.application.use_cases.manage_users import UpdateUser
from backend_trade_manager.domain.models.user import User
from backend_trade_manager.domain.ports.avatar_storage import AvatarStorage
from backend_trade_manager.domain.ports.user_repository import UserRepository


class VerifyOwnPin:
    """Verifica el PIN del usuario de la sesión (puerta del panel de perfil).

    Args:
        verify_pin: Verificador de PIN con bloqueo por intentos.
    """

    def __init__(self, verify_pin: VerifyUserPin) -> None:
        self._verify_pin = verify_pin

    def execute(self, user_id: int, pin: str) -> User:
        """Verifica el PIN.

        Args:
            user_id: Usuario de la sesión.
            pin: PIN actual.

        Returns:
            El usuario.

        Raises:
            PinLockedError: Si el usuario está bloqueado por intentos.
            AuthenticationError: Si el PIN es incorrecto.
        """
        return self._verify_pin.execute(user_id, pin)


class UpdateOwnProfile:
    """Edita nombre, bloqueo de pantalla y PIN propios, o quita la foto.

    Args:
        user_repository: Repositorio de usuarios.
        verify_pin: Verificador de PIN con bloqueo por intentos.
        storage: Almacenamiento de avatares.
    """

    def __init__(
        self,
        user_repository: UserRepository,
        verify_pin: VerifyUserPin,
        storage: AvatarStorage,
    ) -> None:
        self._repo = user_repository
        self._verify_pin = verify_pin
        self._storage = storage

    def execute(
        self,
        user_id: int,
        current_pin: str,
        *,
        name: Optional[str] = None,
        idle_timeout_minutes: Optional[int] = None,
        new_pin: Optional[str] = None,
        remove_avatar: bool = False,
    ) -> User:
        """Verifica el PIN actual y aplica los cambios (los ``None`` no cambian).

        Args:
            user_id: Usuario de la sesión.
            current_pin: PIN actual.
            name: Nombre nuevo.
            idle_timeout_minutes: Minutos de inactividad nuevos.
            new_pin: PIN nuevo de 4 dígitos.
            remove_avatar: Si es True, quita la foto.

        Returns:
            El usuario actualizado.

        Raises:
            PinLockedError: Si el usuario está bloqueado por intentos.
            AuthenticationError: Si el PIN actual es incorrecto.
            ValueError: Nombre, PIN o minutos inválidos, o nombre repetido.
        """
        user = self._verify_pin.execute(user_id, current_pin)
        if name is not None or idle_timeout_minutes is not None or new_pin is not None:
            # Sin rol ni estado: no hay forma de cambiarlos desde el perfil.
            user = UpdateUser(self._repo).execute(
                user_id,
                user_id,
                name=name,
                pin=new_pin,
                idle_timeout_minutes=idle_timeout_minutes,
            )
        if remove_avatar:
            user = RemoveUserAvatar(self._repo, self._storage).execute(user_id)
        return user


class SetOwnAvatar:
    """Sube o reemplaza la foto propia.

    Args:
        user_repository: Repositorio de usuarios.
        verify_pin: Verificador de PIN con bloqueo por intentos.
        storage: Almacenamiento de avatares.
    """

    def __init__(
        self,
        user_repository: UserRepository,
        verify_pin: VerifyUserPin,
        storage: AvatarStorage,
    ) -> None:
        self._repo = user_repository
        self._verify_pin = verify_pin
        self._storage = storage

    def execute(self, user_id: int, current_pin: str, content: bytes) -> User:
        """Verifica el PIN actual y guarda la imagen.

        Args:
            user_id: Usuario de la sesión.
            current_pin: PIN actual.
            content: Bytes de la imagen.

        Returns:
            El usuario actualizado.

        Raises:
            PinLockedError: Si el usuario está bloqueado por intentos.
            AuthenticationError: Si el PIN actual es incorrecto.
            ValueError: Imagen vacía, demasiado grande o de formato no soportado.
        """
        self._verify_pin.execute(user_id, current_pin)
        return SetUserAvatar(self._repo, self._storage).execute(user_id, content)
