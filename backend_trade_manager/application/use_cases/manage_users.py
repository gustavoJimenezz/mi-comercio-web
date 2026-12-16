"""Casos de uso: alta, modificación y baja lógica de usuarios del POS.

Reglas (spec ``frontend_trade_manager/docs/specs/010-abm-de-usuarios``):
- El nombre no se repite entre usuarios activos (en el login se elige por nombre).
- El PIN es de 4 dígitos y se guarda solo como hash bcrypt.
- Siempre queda al menos un administrador activo, y un admin no puede darse
  de baja ni quitarse el rol a sí mismo.
"""

from __future__ import annotations

import re
from typing import Optional

import bcrypt

from backend_trade_manager.application.use_cases.errors import ConflictError, NotFoundError
from backend_trade_manager.domain.models.user import (
    DEFAULT_IDLE_TIMEOUT_MINUTES,
    IDLE_TIMEOUT_DISABLED,
    User,
    UserRole,
)
from backend_trade_manager.domain.ports.user_repository import UserRepository

#: Largo máximo del nombre (columna ``users.name``).
MAX_NAME_LENGTH = 100
#: Rango permitido para los minutos de inactividad antes de bloquear la pantalla.
MIN_IDLE_TIMEOUT_MINUTES = 1
MAX_IDLE_TIMEOUT_MINUTES = 480

_PIN_PATTERN = re.compile(r"^\d{4}$")


def _normalize_name(name: str) -> str:
    """Valida y normaliza el nombre de un usuario.

    Args:
        name: Nombre ingresado.

    Returns:
        El nombre sin espacios al borde.

    Raises:
        ValueError: Si queda vacío o supera ``MAX_NAME_LENGTH``.
    """
    clean = name.strip()
    if not clean or len(clean) > MAX_NAME_LENGTH:
        raise ValueError(f"El nombre debe tener entre 1 y {MAX_NAME_LENGTH} caracteres.")
    return clean


def _hash_pin(pin: str) -> str:
    """Valida el PIN y devuelve su hash bcrypt.

    Args:
        pin: PIN en texto plano.

    Returns:
        Hash bcrypt (60 caracteres).

    Raises:
        ValueError: Si el PIN no tiene exactamente 4 dígitos.
    """
    if not _PIN_PATTERN.match(pin):
        raise ValueError("El PIN debe tener exactamente 4 dígitos.")
    return bcrypt.hashpw(pin.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _validate_idle_timeout(minutes: int) -> int:
    """Valida los minutos de inactividad antes del bloqueo de pantalla.

    ``IDLE_TIMEOUT_DISABLED`` (0) es válido: desactiva el bloqueo. Quién puede
    elegirlo lo decide el esquema de cada endpoint (solo el perfil propio).

    Args:
        minutes: Minutos ingresados.

    Returns:
        Los mismos minutos.

    Raises:
        ValueError: Si no son 0 ni están en el rango permitido.
    """
    if minutes != IDLE_TIMEOUT_DISABLED and not (
        MIN_IDLE_TIMEOUT_MINUTES <= minutes <= MAX_IDLE_TIMEOUT_MINUTES
    ):
        raise ValueError(
            "El bloqueo de pantalla debe ser de "
            f"{MIN_IDLE_TIMEOUT_MINUTES} a {MAX_IDLE_TIMEOUT_MINUTES} minutos, o 0 para desactivarlo."
        )
    return minutes


def _ensure_unique_name(repo: UserRepository, name: str, exclude_id: int = 0) -> None:
    """Verifica que ningún otro usuario activo tenga el mismo nombre.

    Args:
        repo: Repositorio de usuarios.
        name: Nombre ya normalizado.
        exclude_id: Usuario que se está editando (no compite consigo mismo).

    Raises:
        ValueError: Si el nombre ya lo usa otro usuario activo.
    """
    target = name.casefold()
    for user in repo.list_all(include_inactive=False):
        if user.id != exclude_id and user.name.casefold() == target:
            raise ValueError(f"Ya existe un usuario activo con el nombre '{user.name}'.")


def _get_or_404(repo: UserRepository, user_id: int) -> User:
    """Obtiene un usuario o lanza ``NotFoundError``.

    Args:
        repo: Repositorio de usuarios.
        user_id: ID buscado.

    Returns:
        El usuario.

    Raises:
        NotFoundError: Si no existe.
    """
    user = repo.get_by_id(user_id)
    if user is None:
        raise NotFoundError(f"Usuario id={user_id} no encontrado.")
    return user


def _ensure_keeps_admin_access(
    repo: UserRepository, user: User, acting_user_id: int, action: str
) -> None:
    """Impide que un admin activo deje de serlo si es uno mismo o el último.

    Args:
        repo: Repositorio de usuarios.
        user: Admin activo que se va a desactivar o pasar a empleado.
        acting_user_id: Usuario de la sesión que hace el cambio.
        action: Descripción de la acción para el mensaje de error.

    Raises:
        ConflictError: Si es el propio usuario o el último admin activo.
    """
    if user.id == acting_user_id:
        raise ConflictError(f"No podés {action} a tu propio usuario.")
    if repo.count_active_admins() <= 1:
        raise ConflictError(f"No se puede {action} al último administrador activo.")


class CreateUser:
    """Da de alta un usuario.

    Args:
        user_repository: Repositorio de usuarios.
    """

    def __init__(self, user_repository: UserRepository) -> None:
        self._repo = user_repository

    def execute(
        self,
        name: str,
        role: UserRole,
        pin: str,
        idle_timeout_minutes: int = DEFAULT_IDLE_TIMEOUT_MINUTES,
    ) -> User:
        """Valida y persiste un usuario nuevo y activo.

        Args:
            name: Nombre para el selector de login.
            role: Rol del usuario.
            pin: PIN de 4 dígitos en texto plano.
            idle_timeout_minutes: Minutos sin actividad antes de bloquear la pantalla.

        Returns:
            El usuario creado, con su id.

        Raises:
            ValueError: Nombre, PIN o minutos inválidos, o nombre repetido.
        """
        clean_name = _normalize_name(name)
        _ensure_unique_name(self._repo, clean_name)
        user = User(
            name=clean_name,
            role=role,
            pin_hash=_hash_pin(pin),
            idle_timeout_minutes=_validate_idle_timeout(idle_timeout_minutes),
        )
        return self._repo.save(user)


class UpdateUser:
    """Modifica un usuario; los campos en ``None`` no cambian.

    Args:
        user_repository: Repositorio de usuarios.
    """

    def __init__(self, user_repository: UserRepository) -> None:
        self._repo = user_repository

    def execute(
        self,
        user_id: int,
        acting_user_id: int,
        *,
        name: Optional[str] = None,
        role: Optional[UserRole] = None,
        pin: Optional[str] = None,
        idle_timeout_minutes: Optional[int] = None,
        is_active: Optional[bool] = None,
    ) -> User:
        """Aplica los cambios pedidos y persiste el usuario.

        Cambiar el PIN limpia el bloqueo por intentos fallidos.

        Args:
            user_id: Usuario a modificar.
            acting_user_id: Usuario de la sesión que hace el cambio.
            name: Nombre nuevo.
            role: Rol nuevo.
            pin: PIN nuevo de 4 dígitos.
            idle_timeout_minutes: Minutos de inactividad nuevos.
            is_active: Estado nuevo (``True`` reactiva, ``False`` da de baja).

        Returns:
            El usuario actualizado.

        Raises:
            NotFoundError: Si el usuario no existe.
            ValueError: Datos inválidos o nombre repetido.
            ConflictError: Si dejaría sin acceso de admin al propio usuario o
                al último administrador activo.
        """
        user = _get_or_404(self._repo, user_id)
        loses_admin = user.is_active and user.is_admin and (
            is_active is False or (role is not None and role is not UserRole.ADMIN)
        )
        if loses_admin:
            action = "dar de baja" if is_active is False else "quitarle el rol de administrador"
            _ensure_keeps_admin_access(self._repo, user, acting_user_id, action)

        new_name = _normalize_name(name) if name is not None else user.name
        will_be_active = user.is_active if is_active is None else is_active
        if will_be_active and (name is not None or not user.is_active):
            _ensure_unique_name(self._repo, new_name, exclude_id=user.id)

        new_pin_hash = _hash_pin(pin) if pin is not None else None
        new_timeout = (
            _validate_idle_timeout(idle_timeout_minutes) if idle_timeout_minutes is not None else None
        )

        user.name = new_name
        if role is not None:
            user.role = role
        if new_pin_hash is not None:
            user.pin_hash = new_pin_hash
            user.register_successful_pin()
        if new_timeout is not None:
            user.idle_timeout_minutes = new_timeout
        user.is_active = will_be_active
        return self._repo.save(user)


class DeactivateUser:
    """Da de baja lógica un usuario (``is_active = False``).

    Args:
        user_repository: Repositorio de usuarios.
    """

    def __init__(self, user_repository: UserRepository) -> None:
        self._repo = user_repository

    def execute(self, user_id: int, acting_user_id: int) -> None:
        """Desactiva al usuario; sus sesiones dejan de valer en el próximo request.

        Args:
            user_id: Usuario a dar de baja.
            acting_user_id: Usuario de la sesión que hace el cambio.

        Raises:
            NotFoundError: Si el usuario no existe.
            ConflictError: Si es el propio usuario o el último admin activo.
        """
        UpdateUser(self._repo).execute(user_id, acting_user_id, is_active=False)
