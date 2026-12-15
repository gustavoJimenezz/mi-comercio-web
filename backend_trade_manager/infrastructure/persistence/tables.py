"""Definición del esquema de base de datos usando SQLAlchemy Core.

Todas las tablas se definen aquí como objetos ``Table``. El mapeo imperativo
entre estas tablas y las entidades de dominio vive en ``mappings.py``.

Esquema genérico multi-rubro: el catálogo se compone de ``products`` (ficha)
y ``product_variants`` (SKU vendible con unidad, costo, margen y stock). Las
ventas se cobran con uno o más ``payment_methods`` vía ``sale_payments`` y
toda variación de stock queda auditada en ``stock_movements``.

Referencia: doc/aspectos-tecnicos.md (sección "Diseño de Base de Datos").
"""

from __future__ import annotations

from sqlalchemy import (
    CHAR,
    Boolean,
    Column,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    SmallInteger,
    Numeric,
    String,
    Table,
)

from backend_trade_manager.domain.models.cash_movement import CashMovementType
from backend_trade_manager.domain.models.stock_movement import MovementType
from backend_trade_manager.domain.models.store_settings import BusinessMode
from backend_trade_manager.domain.models.user import UserRole

metadata = MetaData()


def _values(enum_cls) -> list[str]:
    """Valores persistidos de un Enum (``.value``, no ``.name``).

    Args:
        enum_cls: Clase Enum.

    Returns:
        Lista de valores.
    """
    return [e.value for e in enum_cls]


MONEY = Numeric(12, 2)
QUANTITY = Numeric(12, 3)

# ---------------------------------------------------------------------------
# store_settings — Configuración global (fila única id=1)
# ---------------------------------------------------------------------------
store_settings_table = Table(
    "store_settings",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=False),
    Column(
        "business_mode",
        SAEnum(BusinessMode, values_callable=_values, name="business_mode_enum"),
        nullable=False,
        server_default=BusinessMode.SIMPLE.value,
    ),
    # Días que dura la autorización de un equipo con Google.
    Column("device_auth_days", SmallInteger, nullable=False, server_default="7"),
    Column("updated_at", DateTime, nullable=False),
)

# ---------------------------------------------------------------------------
# users — Operadores del sistema (autenticación por PIN)
# ---------------------------------------------------------------------------
users_table = Table(
    "users",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("name", String(100), nullable=False),
    Column(
        "role",
        SAEnum(UserRole, values_callable=_values, name="user_role_enum"),
        nullable=False,
    ),
    # Hash bcrypt de 60 caracteres. Nunca almacenar el PIN en texto plano.
    Column("pin_hash", String(60), nullable=False),
    Column("is_active", Boolean, nullable=False, server_default="1"),
    # Minutos sin actividad tras los que se bloquea su pantalla.
    Column("idle_timeout_minutes", SmallInteger, nullable=False, server_default="20"),
    # Bloqueo por intentos de PIN fallidos.
    Column("failed_pin_attempts", SmallInteger, nullable=False, server_default="0"),
    Column("pin_locked_until", DateTime, nullable=True),
    # Archivo del avatar en AVATARS_DIR (NULL = sin avatar).
    Column("avatar_filename", String(64), nullable=True),
)

# ---------------------------------------------------------------------------
# devices — Navegadores autorizados con una cuenta Google (1.ª capa de auth)
# ---------------------------------------------------------------------------
devices_table = Table(
    "devices",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    # SHA-256 (hex) del token de la cookie; el token en claro no se guarda.
    Column("token_hash", CHAR(64), nullable=False, unique=True),
    Column("google_email", String(254), nullable=False),
    Column("google_sub", String(255), nullable=False),
    Column("label", String(200), nullable=False),
    Column("created_at", DateTime, nullable=False),
    Column("last_seen_at", DateTime, nullable=False),
    Column("revoked_at", DateTime, nullable=True),
)

# ---------------------------------------------------------------------------
# user_sessions — Sesiones de usuario con PIN (2.ª capa de auth)
# ---------------------------------------------------------------------------
user_sessions_table = Table(
    "user_sessions",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("token_hash", CHAR(64), nullable=False, unique=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
    Column("device_id", Integer, ForeignKey("devices.id", ondelete="RESTRICT"), nullable=False),
    Column("created_at", DateTime, nullable=False),
    Column("last_activity_at", DateTime, nullable=False),
    Column("expires_at", DateTime, nullable=False),
    Column("locked_at", DateTime, nullable=True),
    Column("revoked_at", DateTime, nullable=True),
    Index("ix_user_sessions_user_id", "user_id"),
    Index("ix_user_sessions_device_id", "device_id"),
)

# ---------------------------------------------------------------------------
# categories — Categorías del catálogo
# ---------------------------------------------------------------------------
categories_table = Table(
    "categories",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("name", String(100), nullable=False, unique=True),
    Column("is_active", Boolean, nullable=False, server_default="1"),
)

# ---------------------------------------------------------------------------
# products — Ficha de catálogo (el FULLTEXT sobre name se crea en la migración)
# ---------------------------------------------------------------------------
products_table = Table(
    "products",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("name", String(250), nullable=False),
    Column(
        "category_id",
        Integer,
        ForeignKey("categories.id", ondelete="SET NULL"),
        nullable=True,
    ),
    Column("is_active", Boolean, nullable=False, server_default="1"),
)

# ---------------------------------------------------------------------------
# product_variants — Presentación vendible (SKU)
# ---------------------------------------------------------------------------
product_variants_table = Table(
    "product_variants",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "product_id",
        Integer,
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column("label", String(150), nullable=False, server_default="Estándar"),
    Column("barcode", String(50), nullable=True, unique=True),
    Column("unit", String(10), nullable=False, server_default="UN"),
    Column("current_cost", MONEY, nullable=False),
    Column("margin_percent", Numeric(15, 4), nullable=False),
    Column("stock", QUANTITY, nullable=False, server_default="0.000"),
    Column("min_stock", QUANTITY, nullable=False, server_default="0.000"),
    Column("is_active", Boolean, nullable=False, server_default="1"),
    Index("ix_product_variants_product_id", "product_id"),
)

# ---------------------------------------------------------------------------
# price_history — Historial de cambios de costo por variante
# ---------------------------------------------------------------------------
price_history_table = Table(
    "price_history",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "variant_id",
        Integer,
        ForeignKey("product_variants.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column("old_cost", MONEY, nullable=False),
    Column("new_cost", MONEY, nullable=False),
    Column("updated_at", DateTime, nullable=False),
    Column(
        "user_id",
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    ),
    Index("ix_price_history_variant_id", "variant_id"),
    Index("ix_price_history_user_id", "user_id"),
)

# ---------------------------------------------------------------------------
# stock_movements — Auditoría de variaciones de stock
# ---------------------------------------------------------------------------
stock_movements_table = Table(
    "stock_movements",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "variant_id",
        Integer,
        ForeignKey("product_variants.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column(
        "movement_type",
        SAEnum(MovementType, values_callable=_values, name="movement_type_enum"),
        nullable=False,
    ),
    Column("quantity_delta", QUANTITY, nullable=False),
    Column("note", String(250), nullable=True),
    Column("created_at", DateTime, nullable=False),
    Column(
        "user_id",
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    ),
    Index("ix_stock_movements_variant_id", "variant_id"),
    Index("ix_stock_movements_user_id", "user_id"),
)

# ---------------------------------------------------------------------------
# payment_methods — Medios de pago configurables
# ---------------------------------------------------------------------------
payment_methods_table = Table(
    "payment_methods",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("code", String(30), nullable=False, unique=True),
    Column("name", String(80), nullable=False),
    Column("is_active", Boolean, nullable=False, server_default="1"),
)

# ---------------------------------------------------------------------------
# cash_closes — Sesión/arqueo de caja
# ---------------------------------------------------------------------------
cash_closes_table = Table(
    "cash_closes",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "user_id",
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column("opened_at", DateTime, nullable=False),
    Column("closed_at", DateTime, nullable=True),
    Column("opening_amount", MONEY, nullable=False),
    Column("closing_amount", MONEY, nullable=True),
    Column("gross_profit_estimate", MONEY, nullable=True),
    Column("total_cost_estimate", MONEY, nullable=True),
    Index("ix_cash_closes_user_id", "user_id"),
)

# ---------------------------------------------------------------------------
# cash_movements — Movimientos manuales de caja (ingresos/egresos)
# ---------------------------------------------------------------------------
cash_movements_table = Table(
    "cash_movements",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "cash_close_id",
        Integer,
        ForeignKey("cash_closes.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column(
        "movement_type",
        SAEnum(CashMovementType, values_callable=_values, name="cash_movement_type_enum"),
        nullable=False,
    ),
    Column("amount", MONEY, nullable=False),
    Column("description", String(250), nullable=False),
    Column("created_at", DateTime, nullable=False),
    Column(
        "user_id",
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    Index("ix_cash_movements_cash_close_id", "cash_close_id"),
    Index("ix_cash_movements_created_at", "created_at"),
    Column(
        "authorized_by_user_id",
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    ),
    Index("ix_cash_movements_user_id", "user_id"),
    Index("ix_cash_movements_authorized_by_user_id", "authorized_by_user_id"),
)

# ---------------------------------------------------------------------------
# sales — Cabecera de venta (total_amount es snapshot)
# ---------------------------------------------------------------------------
sales_table = Table(
    "sales",
    metadata,
    Column("id", CHAR(36), primary_key=True),
    Column(
        "cash_close_id",
        Integer,
        ForeignKey("cash_closes.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column("timestamp", DateTime, nullable=False),
    Column("total_amount", MONEY, nullable=False),
    Column("is_cancelled", Boolean, nullable=False, server_default="0"),
    Column("cancelled_at", DateTime, nullable=True),
    Column(
        "user_id",
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column(
        "cancelled_by_user_id",
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    ),
    Index("ix_sales_timestamp", "timestamp"),
    Index("ix_sales_cash_close_id", "cash_close_id"),
    Index("ix_sales_user_id", "user_id"),
    Column(
        "cancel_authorized_by_user_id",
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    ),
    Index("ix_sales_cancelled_by_user_id", "cancelled_by_user_id"),
    Index("ix_sales_cancel_authorized_by_user_id", "cancel_authorized_by_user_id"),
)

# ---------------------------------------------------------------------------
# sale_payments — Cobro de la venta por medio de pago
# ---------------------------------------------------------------------------
sale_payments_table = Table(
    "sale_payments",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "sale_id",
        CHAR(36),
        ForeignKey("sales.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column(
        "payment_method_id",
        Integer,
        ForeignKey("payment_methods.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column("amount", MONEY, nullable=False),
    Index("ix_sale_payments_sale_id", "sale_id"),
)

# ---------------------------------------------------------------------------
# sale_items — Ítems de venta (price_at_sale y cost_at_sale inmutables)
# ---------------------------------------------------------------------------
sale_items_table = Table(
    "sale_items",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "sale_id",
        CHAR(36),
        ForeignKey("sales.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column(
        "variant_id",
        Integer,
        ForeignKey("product_variants.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column("quantity", QUANTITY, nullable=False),
    Column("price_at_sale", MONEY, nullable=False),
    Column("cost_at_sale", MONEY, nullable=False),
    Index("ix_sale_items_sale_id", "sale_id"),
)
