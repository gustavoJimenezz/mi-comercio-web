"""Entidad Device: navegador autorizado a usar el POS.

Primera capa de autenticación: un navegador queda autorizado cuando alguien
inicia sesión en él con una cuenta Google permitida. Solo desde un equipo
autorizado se puede ver la lista de usuarios e ingresar con PIN.

El token del equipo viaja en una cookie; aquí solo se guarda su hash. La
autorización vence a los ``store_settings.device_auth_days`` días de
``created_at``: después hay que volver a ingresar con Google.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional


@dataclass
class Device:
    """Navegador autorizado por una cuenta Google.

    Attributes:
        token_hash: SHA-256 (hex) del token guardado en la cookie del equipo.
        google_email: Cuenta Google que autorizó el equipo.
        google_sub: Identificador estable de esa cuenta en Google.
        label: Descripción legible del navegador (user-agent resumido).
        created_at: Momento de la autorización.
        last_seen_at: Último uso del equipo.
        revoked_at: Momento de la revocación (None = vigente).
        id: PK asignada por la DB (0 = no persistido).
    """

    token_hash: str
    google_email: str
    google_sub: str
    label: str
    created_at: datetime
    last_seen_at: datetime
    revoked_at: Optional[datetime] = None
    id: int = field(default=0)

    @property
    def is_active(self) -> bool:
        """Indica si el equipo no fue revocado (no considera el vencimiento)."""
        return self.revoked_at is None

    def expires_at(self, auth_days: int) -> datetime:
        """Momento en que vence la autorización.

        Args:
            auth_days: Plazo vigente (``store_settings.device_auth_days``).

        Returns:
            ``created_at`` + ``auth_days`` días.
        """
        return self.created_at + timedelta(days=auth_days)

    def is_valid(self, now: datetime, auth_days: int) -> bool:
        """Indica si el equipo sigue autorizado: sin revocar y sin vencer.

        Args:
            now: Momento de referencia.
            auth_days: Plazo vigente.

        Returns:
            True si se puede usar.
        """
        return self.is_active and now < self.expires_at(auth_days)

    def revoke(self, now: datetime) -> None:
        """Revoca la autorización del equipo (idempotente).

        Args:
            now: Momento de la revocación.
        """
        if self.revoked_at is None:
            self.revoked_at = now
