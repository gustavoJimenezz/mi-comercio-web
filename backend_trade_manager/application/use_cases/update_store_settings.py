"""Caso de uso: actualizar la configuración global del negocio."""

from __future__ import annotations

from typing import Optional

from backend_trade_manager.domain.models.store_settings import BusinessMode, StoreSettings
from backend_trade_manager.domain.ports.store_settings_repository import StoreSettingsRepository


class UpdateStoreSettings:
    """Actualiza la configuración global (solo los campos enviados). El caller hace commit.

    Args:
        settings_repo: Repositorio de configuración.
    """

    def __init__(self, settings_repo: StoreSettingsRepository) -> None:
        self._repo = settings_repo

    def execute(
        self,
        business_mode: Optional[BusinessMode | str] = None,
        device_auth_days: Optional[int] = None,
    ) -> StoreSettings:
        """Cambia los campos indicados; los ``None`` quedan como están.

        Args:
            business_mode: ``SIMPLE``, ``VARIANTS`` o ``WEIGHTED``.
            device_auth_days: Días que dura la autorización de un equipo con Google.

        Returns:
            Configuración actualizada.

        Raises:
            ValueError: Si el modo o el plazo no son válidos.
        """
        settings = self._repo.get()
        if business_mode is not None:
            settings.change_mode(business_mode)
        if device_auth_days is not None:
            settings.change_device_auth_days(device_auth_days)
        return self._repo.save(settings)
