"""Entidad User: representa un operador o administrador del sistema POS."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional

#: Minutos de inactividad tras los que se bloquea la pantalla, si el usuario no define otro.
DEFAULT_IDLE_TIMEOUT_MINUTES = 20
#: Valor de ``idle_timeout_minutes`` que desactiva el bloqueo por inactividad.
IDLE_TIMEOUT_DISABLED = 0
#: Intentos de PIN fallidos consecutivos que bloquean al usuario.
MAX_FAILED_PIN_ATTEMPTS = 5
#: Duración del bloqueo por intentos fallidos.
PIN_LOCKOUT = timedelta(minutes=5)


class UserRole(Enum):
    """Roles disponibles en el sistema POS.

    Attributes:
        ADMIN: Acceso completo (configuración, productos, importación).
        OPERATOR: Acceso restringido (solo ventas).
    """

    ADMIN = "admin"
    OPERATOR = "operator"


@dataclass
class User:
    """Representa un usuario del sistema POS.

    Args:
        name: Nombre para mostrar en la UI de login.
        role: Rol que determina el acceso a funcionalidades.
        pin_hash: Hash bcrypt del PIN numérico. Nunca almacenar en texto plano.
        is_active: Si es False, el usuario no puede iniciar sesión.
        idle_timeout_minutes: Minutos sin actividad tras los que se bloquea
            su pantalla (configurable por usuario; ``IDLE_TIMEOUT_DISABLED``
            = nunca se bloquea por inactividad).
        failed_pin_attempts: Intentos de PIN fallidos consecutivos.
        pin_locked_until: Hasta cuándo rechaza cualquier PIN por exceso de
            intentos (None = no bloqueado).
        avatar_filename: Archivo de su avatar en el almacenamiento de
            imágenes (None = sin avatar).
        id: Identificador único asignado por la DB (None antes de persistir).
    """

    name: str
    role: UserRole
    pin_hash: str
    is_active: bool = True
    idle_timeout_minutes: int = DEFAULT_IDLE_TIMEOUT_MINUTES
    failed_pin_attempts: int = 0
    pin_locked_until: Optional[datetime] = None
    avatar_filename: Optional[str] = None
    id: Optional[int] = None

    @property
    def is_admin(self) -> bool:
        """Indica si el usuario tiene rol ADMIN."""
        return self.role is UserRole.ADMIN

    def is_pin_locked(self, now: datetime) -> bool:
        """Indica si el usuario está bloqueado por intentos fallidos.

        Args:
            now: Momento de referencia.

        Returns:
            True si ``pin_locked_until`` es posterior a ``now``.
        """
        return self.pin_locked_until is not None and self.pin_locked_until > now

    def register_failed_pin(self, now: datetime) -> None:
        """Cuenta un intento fallido y bloquea al llegar al máximo.

        Al bloquear, el contador vuelve a cero: tras el bloqueo hay otros
        ``MAX_FAILED_PIN_ATTEMPTS`` intentos.

        Args:
            now: Momento del intento.
        """
        self.failed_pin_attempts += 1
        if self.failed_pin_attempts >= MAX_FAILED_PIN_ATTEMPTS:
            self.pin_locked_until = now + PIN_LOCKOUT
            self.failed_pin_attempts = 0

    def register_successful_pin(self) -> None:
        """Limpia el contador y el bloqueo tras un PIN correcto."""
        self.failed_pin_attempts = 0
        self.pin_locked_until = None
