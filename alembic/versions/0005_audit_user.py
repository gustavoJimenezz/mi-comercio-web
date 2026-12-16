"""Auditoría por usuario: quién hizo cada venta, anulación y movimiento.

Agrega la referencia al usuario (``users.id``) que ejecutó cada operación:

- ``sales.user_id``: cajero que registró la venta.
- ``sales.cancelled_by_user_id``: usuario que la anuló.
- ``stock_movements.user_id``: usuario que originó el movimiento.
- ``cash_movements.user_id``: usuario que registró el ingreso o egreso.
- ``price_history.user_id``: usuario que cambió el costo.

Datos existentes: las ventas y los movimientos de caja se asignan al usuario
que abrió su sesión de caja (``cash_closes.user_id``), que es el mejor dato
disponible. Por eso ``sales.user_id`` y ``cash_movements.user_id`` quedan
NOT NULL. El resto queda NULL en los registros anteriores a esta migración
(no hay forma de saber quién los hizo).

Revision ID: 0005_audit_user
Revises: 0004_cash_movement_type
Create Date: 2026-12-14 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005_audit_user"
down_revision: Union[str, Sequence[str], None] = "0004_cash_movement_type"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (tabla, columna) de cada referencia a users.id que agrega esta migración.
_AUDIT_COLUMNS: list[tuple[str, str]] = [
    ("sales", "user_id"),
    ("sales", "cancelled_by_user_id"),
    ("stock_movements", "user_id"),
    ("cash_movements", "user_id"),
    ("price_history", "user_id"),
]


def _fk_name(table: str, column: str) -> str:
    """Nombre de la FK de una columna de auditoría.

    Args:
        table: Tabla que contiene la columna.
        column: Columna que referencia ``users.id``.

    Returns:
        Nombre de la restricción.
    """
    return f"fk_{table}_{column}"


def _ix_name(table: str, column: str) -> str:
    """Nombre del índice de una columna de auditoría.

    Args:
        table: Tabla que contiene la columna.
        column: Columna indexada.

    Returns:
        Nombre del índice.
    """
    return f"ix_{table}_{column}"


def upgrade() -> None:
    """Agrega las columnas, completa los datos existentes y crea FK e índices."""
    for table, column in _AUDIT_COLUMNS:
        op.add_column(table, sa.Column(column, sa.Integer(), nullable=True))

    # Ventas y movimientos de caja existentes: al usuario que abrió la caja.
    op.execute(
        "UPDATE sales s JOIN cash_closes c ON c.id = s.cash_close_id "
        "SET s.user_id = c.user_id"
    )
    op.execute(
        "UPDATE cash_movements m JOIN cash_closes c ON c.id = m.cash_close_id "
        "SET m.user_id = c.user_id"
    )
    op.alter_column("sales", "user_id", existing_type=sa.Integer(), nullable=False)
    op.alter_column("cash_movements", "user_id", existing_type=sa.Integer(), nullable=False)

    # Índice antes que la FK: así InnoDB la apoya en él y no crea uno duplicado.
    for table, column in _AUDIT_COLUMNS:
        op.create_index(_ix_name(table, column), table, [column])
        op.create_foreign_key(
            _fk_name(table, column), table, "users", [column], ["id"], ondelete="RESTRICT"
        )


def downgrade() -> None:
    """Quita FK, índices y columnas de auditoría."""
    for table, column in reversed(_AUDIT_COLUMNS):
        op.drop_constraint(_fk_name(table, column), table, type_="foreignkey")
        op.drop_index(_ix_name(table, column), table_name=table)
        op.drop_column(table, column)
