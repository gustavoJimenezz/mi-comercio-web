"""Autenticación en dos capas: equipos autorizados, sesiones en servidor y supervisor.

- ``devices``: navegadores autorizados con una cuenta Google (1.ª capa).
- ``user_sessions``: sesiones de usuario con PIN, revocables (2.ª capa).
- ``users``: tiempo de bloqueo por inactividad por usuario y bloqueo por
  intentos de PIN fallidos.
- ``sales.cancel_authorized_by_user_id`` y ``cash_movements.authorized_by_user_id``:
  administrador que autorizó la anulación o el egreso de un operador.

Revision ID: 0006_auth_sessions
Revises: 0005_audit_user
Create Date: 2026-12-14 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0006_auth_sessions"
down_revision: Union[str, Sequence[str], None] = "0005_audit_user"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (tabla, columna) de cada referencia a users.id del administrador que autorizó.
_AUTHORIZED_BY_COLUMNS: list[tuple[str, str]] = [
    ("sales", "cancel_authorized_by_user_id"),
    ("cash_movements", "authorized_by_user_id"),
]


def upgrade() -> None:
    """Crea las tablas de autenticación y agrega las columnas nuevas."""
    op.add_column(
        "users",
        sa.Column("idle_timeout_minutes", sa.SmallInteger(), nullable=False, server_default="20"),
    )
    op.add_column(
        "users",
        sa.Column("failed_pin_attempts", sa.SmallInteger(), nullable=False, server_default="0"),
    )
    op.add_column("users", sa.Column("pin_locked_until", sa.DateTime(), nullable=True))

    op.create_table(
        "devices",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("token_hash", sa.CHAR(64), nullable=False),
        sa.Column("google_email", sa.String(254), nullable=False),
        sa.Column("google_sub", sa.String(255), nullable=False),
        sa.Column("label", sa.String(200), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("token_hash", name="uq_devices_token_hash"),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
    )

    op.create_table(
        "user_sessions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("token_hash", sa.CHAR(64), nullable=False),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="RESTRICT", name="fk_user_sessions_user_id"),
            nullable=False,
        ),
        sa.Column(
            "device_id",
            sa.Integer(),
            sa.ForeignKey("devices.id", ondelete="RESTRICT", name="fk_user_sessions_device_id"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("last_activity_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("locked_at", sa.DateTime(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("token_hash", name="uq_user_sessions_token_hash"),
        sa.Index("ix_user_sessions_user_id", "user_id"),
        sa.Index("ix_user_sessions_device_id", "device_id"),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
    )

    # Índice antes que la FK: así InnoDB la apoya en él y no crea uno duplicado.
    for table, column in _AUTHORIZED_BY_COLUMNS:
        op.add_column(table, sa.Column(column, sa.Integer(), nullable=True))
        op.create_index(f"ix_{table}_{column}", table, [column])
        op.create_foreign_key(
            f"fk_{table}_{column}", table, "users", [column], ["id"], ondelete="RESTRICT"
        )


def downgrade() -> None:
    """Quita las columnas y tablas de autenticación."""
    for table, column in reversed(_AUTHORIZED_BY_COLUMNS):
        op.drop_constraint(f"fk_{table}_{column}", table, type_="foreignkey")
        op.drop_index(f"ix_{table}_{column}", table_name=table)
        op.drop_column(table, column)

    op.drop_table("user_sessions")
    op.drop_table("devices")

    op.drop_column("users", "pin_locked_until")
    op.drop_column("users", "failed_pin_attempts")
    op.drop_column("users", "idle_timeout_minutes")
