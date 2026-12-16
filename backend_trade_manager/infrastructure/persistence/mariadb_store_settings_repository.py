"""Adaptador MariaDB de ``StoreSettingsRepository`` (ORM imperativo)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from backend_trade_manager.domain.models.store_settings import STORE_SETTINGS_ID, StoreSettings
from backend_trade_manager.domain.ports.store_settings_repository import StoreSettingsRepository


class MariadbStoreSettingsRepository:
    """Persistencia de la configuración global (fila única). No hace commit.

    Args:
        session: Sesión SQLAlchemy activa.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self) -> StoreSettings:
        """Retorna la configuración; si la fila no existe, la crea por defecto.

        Returns:
            StoreSettings.
        """
        settings = self._session.get(StoreSettings, STORE_SETTINGS_ID)
        if settings is None:
            settings = StoreSettings()
            self._session.add(settings)
            self._session.flush()
        return settings

    def save(self, settings: StoreSettings) -> StoreSettings:
        """Persiste la configuración.

        Args:
            settings: Configuración a guardar.

        Returns:
            La configuración persistida.
        """
        settings.id = STORE_SETTINGS_ID
        merged = self._session.merge(settings)
        self._session.flush()
        return merged


_: StoreSettingsRepository = MariadbStoreSettingsRepository.__new__(
    MariadbStoreSettingsRepository
)
