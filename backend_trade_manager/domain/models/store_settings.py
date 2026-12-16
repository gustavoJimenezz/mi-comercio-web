"""Entidad de dominio StoreSettings (configuración global del negocio).

``business_mode`` solo determina cómo se presenta el POS en la interfaz;
el dominio siempre opera con variantes y cantidades decimales:

- ``SIMPLE``: una presentación por producto, oculta en la UI (kiosco, almacén).
- ``VARIANTS``: la UI muestra y permite elegir presentaciones (indumentaria).
- ``WEIGHTED``: la UI prioriza el ingreso de peso/medida (verdulería, fiambrería).

``device_auth_days`` define cada cuántos días un equipo autorizado tiene que
volver a ingresar con Google.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

STORE_SETTINGS_ID = 1
"""La configuración es una fila única."""

DEFAULT_DEVICE_AUTH_DAYS = 7
"""Días que dura la autorización de un equipo si no se configura otro valor."""
MIN_DEVICE_AUTH_DAYS = 1
MAX_DEVICE_AUTH_DAYS = 365


class BusinessMode(str, Enum):
    """Modo de presentación del POS."""

    SIMPLE = "SIMPLE"
    VARIANTS = "VARIANTS"
    WEIGHTED = "WEIGHTED"


@dataclass
class StoreSettings:
    """Configuración global del negocio.

    Attributes:
        business_mode: Modo de presentación del POS.
        device_auth_days: Días que dura la autorización de un equipo con
            Google; vencido el plazo, el equipo vuelve a pedir el ingreso.
        updated_at: Momento de la última modificación.
        id: Siempre ``STORE_SETTINGS_ID``.
    """

    business_mode: BusinessMode = BusinessMode.SIMPLE
    device_auth_days: int = DEFAULT_DEVICE_AUTH_DAYS
    updated_at: datetime = field(default_factory=datetime.now)
    id: int = STORE_SETTINGS_ID

    def __post_init__(self) -> None:
        """Normaliza ``business_mode`` y valida ``device_auth_days``.

        Raises:
            ValueError: Si el modo o el plazo no son válidos.
        """
        self.business_mode = BusinessMode(self.business_mode)
        self._validate_device_auth_days(self.device_auth_days)

    @staticmethod
    def _validate_device_auth_days(days: int) -> None:
        """Valida el plazo de autorización de equipos.

        Args:
            days: Días propuestos.

        Raises:
            ValueError: Si está fuera de ``[MIN_DEVICE_AUTH_DAYS, MAX_DEVICE_AUTH_DAYS]``.
        """
        if not MIN_DEVICE_AUTH_DAYS <= days <= MAX_DEVICE_AUTH_DAYS:
            raise ValueError(
                f"Los días de autorización de equipos deben estar entre "
                f"{MIN_DEVICE_AUTH_DAYS} y {MAX_DEVICE_AUTH_DAYS}."
            )

    def change_device_auth_days(self, days: int, when: datetime | None = None) -> None:
        """Cambia cada cuántos días los equipos vuelven a ingresar con Google.

        Aplica también a los equipos ya autorizados: su vencimiento se calcula
        desde la fecha de autorización con el plazo vigente.

        Args:
            days: Nuevo plazo en días.
            when: Momento del cambio (por defecto: ahora).

        Raises:
            ValueError: Si el plazo está fuera de rango.
        """
        self._validate_device_auth_days(days)
        self.device_auth_days = days
        self.updated_at = when or datetime.now()

    def change_mode(self, mode: BusinessMode | str, when: datetime | None = None) -> None:
        """Cambia el modo de negocio.

        Args:
            mode: Nuevo modo.
            when: Momento del cambio (por defecto: ahora).

        Raises:
            ValueError: Si el modo no es válido.
        """
        self.business_mode = BusinessMode(mode)
        self.updated_at = when or datetime.now()
