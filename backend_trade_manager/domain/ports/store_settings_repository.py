"""Puerto de salida: configuración global del negocio."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from backend_trade_manager.domain.models.store_settings import StoreSettings


@runtime_checkable
class StoreSettingsRepository(Protocol):
    """Puerto de persistencia de ``StoreSettings`` (fila única)."""

    def get(self) -> StoreSettings:
        """Retorna la configuración vigente (crea la fila por defecto si falta).

        Returns:
            StoreSettings.
        """
        ...

    def save(self, settings: StoreSettings) -> StoreSettings:
        """Persiste la configuración.

        Args:
            settings: Configuración a guardar.

        Returns:
            La configuración persistida.
        """
        ...
