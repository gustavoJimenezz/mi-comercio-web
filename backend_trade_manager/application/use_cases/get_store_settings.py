"""Caso de uso: obtener la configuración global del negocio."""

from __future__ import annotations

from backend_trade_manager.domain.models.store_settings import StoreSettings
from backend_trade_manager.domain.ports.store_settings_repository import StoreSettingsRepository


class GetStoreSettings:
    """Retorna la configuración vigente.

    Args:
        settings_repo: Repositorio de configuración.
    """

    def __init__(self, settings_repo: StoreSettingsRepository) -> None:
        self._repo = settings_repo

    def execute(self) -> StoreSettings:
        """Obtiene la configuración.

        Returns:
            StoreSettings.
        """
        return self._repo.get()
