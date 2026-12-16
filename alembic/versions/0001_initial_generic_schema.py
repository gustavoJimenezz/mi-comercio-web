"""Esquema base genérico multi-rubro.

Reemplaza el historial de migraciones del POS de kiosco por un esquema limpio:

- ``products`` (ficha) + ``product_variants`` (SKU con unidad, costo, margen y
  stock ``NUMERIC(12,3)``).
- ``payment_methods`` configurables y ``sale_payments`` (pagos mixtos).
- ``stock_movements`` (auditoría de stock) y ``price_history`` por variante.
- ``cash_closes.user_id`` (usuario que opera la caja).
- ``store_settings.business_mode`` (SIMPLE | VARIANTS | WEIGHTED).

Seeds: usuario "Administrador" (PIN 1234, cambiar tras el primer uso),
categoría "General", medios de pago CASH/DEBIT/TRANSFER y configuración SIMPLE.

Requiere una base vacía (recrear la DB antes de ``alembic upgrade head``).

Revision ID: 0001_generic
Revises:
Create Date: 2026-12-03 00:00:00.000000
"""

from datetime import datetime
from typing import Sequence, Union

import bcrypt
import sqlalchemy as sa
from alembic import op

revision: str = "0001_generic"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

MONEY = sa.Numeric(12, 2)
QUANTITY = sa.Numeric(12, 3)

USER_ROLE_ENUM = sa.Enum("admin", "operator", name="user_role_enum")
BUSINESS_MODE_ENUM = sa.Enum("SIMPLE", "VARIANTS", "WEIGHTED", name="business_mode_enum")
MOVEMENT_TYPE_ENUM = sa.Enum(
    "SALE", "SALE_CANCEL", "RESTOCK", "ADJUSTMENT", name="movement_type_enum"
)

DEFAULT_PAYMENT_METHODS = [
    ("CASH", "Efectivo"),
    ("DEBIT", "Débito"),
    ("TRANSFER", "Transferencia"),
]


def upgrade() -> None:
    """Crea todas las tablas, el índice FULLTEXT y los datos iniciales."""
    op.create_table(
        "store_settings",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=False),
        sa.Column("business_mode", BUSINESS_MODE_ENUM, nullable=False, server_default="SIMPLE"),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )

    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("role", USER_ROLE_ENUM, nullable=False),
        sa.Column("pin_hash", sa.String(60), nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="1"),
    )

    op.create_table(
        "categories",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="1"),
    )

    op.create_table(
        "products",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(250), nullable=False),
        sa.Column(
            "category_id",
            sa.Integer,
            sa.ForeignKey("categories.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="1"),
    )
    op.execute("CREATE FULLTEXT INDEX ix_products_name_fulltext ON products(name)")

    op.create_table(
        "product_variants",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column(
            "product_id",
            sa.Integer,
            sa.ForeignKey("products.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("label", sa.String(150), nullable=False, server_default="Estándar"),
        sa.Column("barcode", sa.String(50), nullable=True, unique=True),
        sa.Column("unit", sa.String(10), nullable=False, server_default="UN"),
        sa.Column("current_cost", MONEY, nullable=False),
        sa.Column("margin_percent", sa.Numeric(15, 4), nullable=False),
        sa.Column("stock", QUANTITY, nullable=False, server_default="0.000"),
        sa.Column("min_stock", QUANTITY, nullable=False, server_default="0.000"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="1"),
    )
    op.create_index("ix_product_variants_product_id", "product_variants", ["product_id"])

    op.create_table(
        "price_history",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column(
            "variant_id",
            sa.Integer,
            sa.ForeignKey("product_variants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("old_cost", MONEY, nullable=False),
        sa.Column("new_cost", MONEY, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_price_history_variant_id", "price_history", ["variant_id"])

    op.create_table(
        "stock_movements",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column(
            "variant_id",
            sa.Integer,
            sa.ForeignKey("product_variants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("movement_type", MOVEMENT_TYPE_ENUM, nullable=False),
        sa.Column("quantity_delta", QUANTITY, nullable=False),
        sa.Column("note", sa.String(250), nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_stock_movements_variant_id", "stock_movements", ["variant_id"])

    op.create_table(
        "payment_methods",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("code", sa.String(30), nullable=False, unique=True),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="1"),
    )

    op.create_table(
        "cash_closes",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column(
            "user_id",
            sa.Integer,
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("opened_at", sa.DateTime, nullable=False),
        sa.Column("closed_at", sa.DateTime, nullable=True),
        sa.Column("opening_amount", MONEY, nullable=False),
        sa.Column("closing_amount", MONEY, nullable=True),
        sa.Column("gross_profit_estimate", MONEY, nullable=True),
        sa.Column("total_cost_estimate", MONEY, nullable=True),
    )
    op.create_index("ix_cash_closes_user_id", "cash_closes", ["user_id"])

    op.create_table(
        "cash_movements",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column(
            "cash_close_id",
            sa.Integer,
            sa.ForeignKey("cash_closes.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("amount", MONEY, nullable=False),
        sa.Column("description", sa.String(250), nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_cash_movements_cash_close_id", "cash_movements", ["cash_close_id"])

    op.create_table(
        "sales",
        sa.Column("id", sa.CHAR(36), primary_key=True),
        sa.Column(
            "cash_close_id",
            sa.Integer,
            sa.ForeignKey("cash_closes.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("timestamp", sa.DateTime, nullable=False),
        sa.Column("total_amount", MONEY, nullable=False),
        sa.Column("is_cancelled", sa.Boolean, nullable=False, server_default="0"),
        sa.Column("cancelled_at", sa.DateTime, nullable=True),
    )
    op.create_index("ix_sales_timestamp", "sales", ["timestamp"])
    op.create_index("ix_sales_cash_close_id", "sales", ["cash_close_id"])

    op.create_table(
        "sale_payments",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column(
            "sale_id",
            sa.CHAR(36),
            sa.ForeignKey("sales.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "payment_method_id",
            sa.Integer,
            sa.ForeignKey("payment_methods.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("amount", MONEY, nullable=False),
    )
    op.create_index("ix_sale_payments_sale_id", "sale_payments", ["sale_id"])

    op.create_table(
        "sale_items",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column(
            "sale_id",
            sa.CHAR(36),
            sa.ForeignKey("sales.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "variant_id",
            sa.Integer,
            sa.ForeignKey("product_variants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("quantity", QUANTITY, nullable=False),
        sa.Column("price_at_sale", MONEY, nullable=False),
        sa.Column("cost_at_sale", MONEY, nullable=False),
    )
    op.create_index("ix_sale_items_sale_id", "sale_items", ["sale_id"])

    _seed()


def _seed() -> None:
    """Inserta los datos mínimos para operar."""
    pin_hash = bcrypt.hashpw(b"1234", bcrypt.gensalt()).decode("utf-8")
    op.execute(
        sa.text(
            "INSERT INTO users (name, role, pin_hash, is_active) "
            "VALUES ('Administrador', 'admin', :pin_hash, 1)"
        ).bindparams(pin_hash=pin_hash)
    )
    op.execute(sa.text("INSERT INTO categories (name, is_active) VALUES ('General', 1)"))
    for code, name in DEFAULT_PAYMENT_METHODS:
        op.execute(
            sa.text(
                "INSERT INTO payment_methods (code, name, is_active) VALUES (:code, :name, 1)"
            ).bindparams(code=code, name=name)
        )
    op.execute(
        sa.text(
            "INSERT INTO store_settings (id, business_mode, updated_at) "
            "VALUES (1, 'SIMPLE', :now)"
        ).bindparams(now=datetime.now())
    )


def downgrade() -> None:
    """Elimina todo el esquema (orden inverso a las dependencias)."""
    for table in (
        "sale_items",
        "sale_payments",
        "sales",
        "cash_movements",
        "cash_closes",
        "payment_methods",
        "stock_movements",
        "price_history",
        "product_variants",
        "products",
        "categories",
        "users",
        "store_settings",
    ):
        op.drop_table(table)
