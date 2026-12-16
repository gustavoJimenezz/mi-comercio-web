"""Tipo de movimiento de caja (gasto, retiro, pago a proveedor, ingreso).

Agrega ``cash_movements.movement_type`` para distinguir los gastos (que
reducen la ganancia neta) de los retiros y pagos a proveedor (que no). Los
movimientos existentes se clasifican así: positivos → ``INCOME``; negativos →
``EXPENSE`` (criterio conservador: no sobreestima la ganancia).

Agrega también un índice por ``created_at`` para el reporte de ganancia diaria.

Revision ID: 0004_cash_movement_type
Revises: 0001_generic
Create Date: 2026-12-11 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004_cash_movement_type"
down_revision: Union[str, Sequence[str], None] = "0001_generic"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CASH_MOVEMENT_TYPE_ENUM = sa.Enum(
    "INCOME", "EXPENSE", "WITHDRAWAL", "SUPPLIER_PAYMENT", name="cash_movement_type_enum"
)


def upgrade() -> None:
    """Agrega la columna, clasifica los movimientos existentes e indexa la fecha."""
    op.add_column(
        "cash_movements",
        sa.Column("movement_type", CASH_MOVEMENT_TYPE_ENUM, nullable=True),
    )
    op.execute(
        "UPDATE cash_movements "
        "SET movement_type = CASE WHEN amount > 0 THEN 'INCOME' ELSE 'EXPENSE' END"
    )
    op.alter_column(
        "cash_movements",
        "movement_type",
        existing_type=CASH_MOVEMENT_TYPE_ENUM,
        nullable=False,
    )
    op.create_index("ix_cash_movements_created_at", "cash_movements", ["created_at"])


def downgrade() -> None:
    """Quita el índice y la columna de tipo."""
    op.drop_index("ix_cash_movements_created_at", table_name="cash_movements")
    op.drop_column("cash_movements", "movement_type")
