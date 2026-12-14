"""Mapeo imperativo (classical mapping) de entidades de dominio con SQLAlchemy 2.0.

Vincula las clases Python del dominio con las tablas de ``tables.py`` sin que
el dominio importe nada de SQLAlchemy.

Entidades mapeadas:
- ``Product`` → ``products`` (+ relationship ``variants``)
- ``ProductVariant`` → ``product_variants``
- ``PaymentMethod`` → ``payment_methods``
- ``StoreSettings`` → ``store_settings``
- ``CashClose`` → ``cash_closes``
- ``User`` → ``users``
- ``Device`` → ``devices``
- ``UserSession`` → ``user_sessions``

Ventas, ítems, pagos, movimientos de stock/caja, categorías e historial de
precios se persisten con Core SQL en sus repositorios.
"""

from __future__ import annotations

from sqlalchemy.orm import registry, relationship

from backend_trade_manager.domain.models.cash_close import CashClose
from backend_trade_manager.domain.models.device import Device
from backend_trade_manager.domain.models.payment_method import PaymentMethod
from backend_trade_manager.domain.models.product import Product, ProductVariant
from backend_trade_manager.domain.models.store_settings import StoreSettings
from backend_trade_manager.domain.models.user import User
from backend_trade_manager.domain.models.user_session import UserSession
from .tables import (
    cash_closes_table,
    devices_table,
    payment_methods_table,
    product_variants_table,
    products_table,
    store_settings_table,
    user_sessions_table,
    users_table,
)

mapper_registry = registry()

_mappings_configured: bool = False


def configure_mappings() -> None:
    """Aplica el mapeo imperativo entre entidades de dominio y tablas.

    Debe invocarse una sola vez al arrancar la aplicación, antes de crear
    repositorios. Es idempotente.
    """
    global _mappings_configured
    if _mappings_configured:
        return

    mapper_registry.map_imperatively(ProductVariant, product_variants_table)

    mapper_registry.map_imperatively(
        Product,
        products_table,
        properties={
            "variants": relationship(
                ProductVariant,
                order_by=product_variants_table.c.id,
                cascade="save-update, merge",
                lazy="selectin",
            ),
        },
    )

    mapper_registry.map_imperatively(PaymentMethod, payment_methods_table)
    mapper_registry.map_imperatively(StoreSettings, store_settings_table)
    mapper_registry.map_imperatively(CashClose, cash_closes_table)
    mapper_registry.map_imperatively(User, users_table)
    mapper_registry.map_imperatively(Device, devices_table)
    mapper_registry.map_imperatively(UserSession, user_sessions_table)

    _mappings_configured = True
