"""Caso de uso: autorización puntual de un supervisor (admin) para una acción sensible.

Un operador sin rol admin puede anular una venta o registrar un egreso de caja
si un administrador presente ingresa su PIN en esa misma operación. La sesión
no cambia: la operación queda a nombre del operador y, además, de quien la
autorizó.
"""

from __future__ import annotations

from typing import Optional

from backend_trade_manager.application.use_cases.authenticate_user import (
    AuthenticationError,
    NotAdminError,
    VerifyUserPin,
)


class SupervisorRequiredError(Exception):
    """La acción exige la autorización de un administrador y no se envió."""

    def __init__(self) -> None:
        super().__init__("Esta acción requiere la autorización de un administrador.")


class AuthorizeSupervisor:
    """Decide si una acción sensible necesita supervisor y lo valida.

    Args:
        verify_pin: Verificador de PIN (con bloqueo por intentos).
    """

    def __init__(self, verify_pin: VerifyUserPin) -> None:
        self._verify_pin = verify_pin

    def execute(
        self,
        *,
        operator_is_admin: bool,
        supervisor_user_id: Optional[int],
        supervisor_pin: Optional[str],
    ) -> Optional[int]:
        """Valida la autorización y devuelve quién autorizó.

        Args:
            operator_is_admin: Si quien opera ya es admin (no necesita supervisor).
            supervisor_user_id: Administrador que autoriza (None si no se envió).
            supervisor_pin: PIN de ese administrador.

        Returns:
            ``None`` si quien opera es admin; si no, el id del supervisor.

        Raises:
            SupervisorRequiredError: Si hace falta supervisor y no se envió.
            AuthenticationError: Si el PIN es incorrecto o el usuario no existe.
            PinLockedError: Si el supervisor está bloqueado por intentos.
            NotAdminError: Si el usuario indicado no es admin.
        """
        if operator_is_admin:
            return None
        if supervisor_user_id is None or not supervisor_pin:
            raise SupervisorRequiredError()
        supervisor = self._verify_pin.execute(supervisor_user_id, supervisor_pin, admin_only=True)
        return supervisor.id


__all__ = [
    "AuthenticationError",
    "AuthorizeSupervisor",
    "NotAdminError",
    "SupervisorRequiredError",
]
