"""Vencimiento de la autorización de equipos: ``store_settings.device_auth_days``.

Cada cuántos días un equipo autorizado con Google tiene que volver a ingresar.
Por defecto 7. Configurable con ``PUT /api/settings``.

Revision ID: 0007_device_auth_days
Revises: 0006_auth_sessions
Create Date: 2026-12-14 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0007_device_auth_days"
down_revision: Union[str, Sequence[str], None] = "0006_auth_sessions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Agrega el plazo de autorización de equipos (7 días por defecto)."""
    op.add_column(
        "store_settings",
        sa.Column("device_auth_days", sa.SmallInteger(), nullable=False, server_default="7"),
    )


def downgrade() -> None:
    """Quita el plazo de autorización de equipos."""
    op.drop_column("store_settings", "device_auth_days")
