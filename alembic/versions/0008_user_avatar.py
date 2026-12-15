"""Avatar de usuario: ``users.avatar_filename``.

Nombre del archivo de imagen guardado en ``AVATARS_DIR`` (NULL = sin avatar).
La imagen vive en disco; la base solo guarda el nombre.

Revision ID: 0008_user_avatar
Revises: 0007_device_auth_days
Create Date: 2026-12-15 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0008_user_avatar"
down_revision: Union[str, Sequence[str], None] = "0007_device_auth_days"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Agrega el nombre de archivo del avatar (nullable)."""
    op.add_column("users", sa.Column("avatar_filename", sa.String(64), nullable=True))


def downgrade() -> None:
    """Quita el avatar de los usuarios (los archivos en disco no se tocan)."""
    op.drop_column("users", "avatar_filename")
