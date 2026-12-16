"""Adaptador de infraestructura: persistencia atómica de ventas en MariaDB.

Implementa ``SaleRepository`` y ``SaleQueryRepository`` con SQLAlchemy Core.

``save`` ejecuta en una sola transacción: INSERT ``sales`` + ``sale_items``
(con ``price_at_sale`` y ``cost_at_sale`` inmutables) + ``sale_payments``,
descuento de ``product_variants.stock`` y registro de ``stock_movements``
(SALE). ``cancel`` revierte stock con movimientos SALE_CANCEL.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend_trade_manager.domain.models.sale import Sale, SaleItem, SalePayment
from backend_trade_manager.domain.models.stock_movement import MovementType
from backend_trade_manager.infrastructure.persistence.tables import (
    payment_methods_table,
    product_variants_table,
    products_table,
    sale_items_table,
    sale_payments_table,
    sales_table,
    stock_movements_table,
)


class MariadbSaleRepository:
    """Implementación MariaDB de ``SaleRepository`` y ``SaleQueryRepository``.

    Args:
        session: Sesión SQLAlchemy activa. ``save`` y ``cancel`` confirman
            (commit) o revierten (rollback) la transacción completa.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    # ------------------------------------------------------------------
    # Escritura
    # ------------------------------------------------------------------

    def save(self, sale: Sale) -> Sale:
        """Persiste la venta completa y descuenta stock de forma atómica.

        Args:
            sale: Venta con ítems y pagos validados.

        Returns:
            La misma venta.

        Raises:
            Exception: Propaga el error original tras el rollback.
        """
        sale_id = str(sale.id)
        try:
            self._session.execute(
                sales_table.insert().values(
                    id=sale_id,
                    cash_close_id=sale.cash_close_id,
                    timestamp=sale.timestamp,
                    total_amount=sale.total_amount.amount,
                    is_cancelled=False,
                    cancelled_at=None,
                    user_id=sale.user_id,
                )
            )
            self._session.execute(
                sale_items_table.insert(),
                [
                    {
                        "sale_id": sale_id,
                        "variant_id": item.variant_id,
                        "quantity": item.quantity,
                        "price_at_sale": item.price_at_sale,
                        "cost_at_sale": item.cost_at_sale,
                    }
                    for item in sale.items
                ],
            )
            self._session.execute(
                sale_payments_table.insert(),
                [
                    {
                        "sale_id": sale_id,
                        "payment_method_id": p.payment_method_id,
                        "amount": p.amount,
                    }
                    for p in sale.payments
                ],
            )
            self._apply_stock(
                sale.items,
                sign=Decimal("-1"),
                movement_type=MovementType.SALE,
                note=f"Venta {sale_id}",
                when=sale.timestamp,
                user_id=sale.user_id,
            )
            self._session.commit()
            return sale
        except Exception:
            self._session.rollback()
            raise

    def _apply_stock(
        self,
        items: list[SaleItem],
        sign: Decimal,
        movement_type: MovementType,
        note: str,
        when: datetime,
        user_id: Optional[int],
    ) -> None:
        """Actualiza stock por variante y registra los movimientos.

        Agrupa por variante para emitir un único UPDATE y movimiento por SKU.

        Args:
            items: Ítems de la venta.
            sign: ``-1`` para venta, ``+1`` para anulación.
            movement_type: Tipo de movimiento a registrar.
            note: Nota del movimiento.
            when: Momento del movimiento.
            user_id: Usuario que vendió o anuló.
        """
        per_variant: dict[int, Decimal] = defaultdict(lambda: Decimal("0"))
        for item in items:
            per_variant[item.variant_id] += item.quantity

        movements = []
        for variant_id, qty in per_variant.items():
            delta = qty * sign
            self._session.execute(
                product_variants_table.update()
                .where(product_variants_table.c.id == variant_id)
                .values(stock=product_variants_table.c.stock + delta)
            )
            movements.append(
                {
                    "variant_id": variant_id,
                    "movement_type": movement_type.value,
                    "quantity_delta": delta,
                    "note": note[:250],
                    "created_at": when,
                    "user_id": user_id,
                }
            )
        if movements:
            self._session.execute(stock_movements_table.insert(), movements)

    def get_by_id(self, sale_id: UUID) -> Optional[Sale]:
        """Carga una venta con ítems y pagos.

        Args:
            sale_id: UUID de la venta.

        Returns:
            Sale o None.
        """
        row = self._session.execute(
            sales_table.select().where(sales_table.c.id == str(sale_id))
        ).fetchone()
        if row is None:
            return None
        items = [
            SaleItem(
                variant_id=r.variant_id,
                quantity=Decimal(str(r.quantity)),
                price_at_sale=Decimal(str(r.price_at_sale)),
                cost_at_sale=Decimal(str(r.cost_at_sale)),
                id=r.id,
            )
            for r in self._session.execute(
                sale_items_table.select()
                .where(sale_items_table.c.sale_id == str(sale_id))
                .order_by(sale_items_table.c.id)
            ).fetchall()
        ]
        payments = self._load_payments([str(sale_id)]).get(str(sale_id), [])
        return self._row_to_sale(row, items=items, payments=payments)

    def cancel(
        self, sale_id: UUID, user_id: int, authorized_by_user_id: Optional[int] = None
    ) -> None:
        """Anula la venta y repone stock (SALE_CANCEL) de forma atómica.

        Bloquea la cabecera con ``FOR UPDATE`` para evitar doble anulación
        concurrente.

        Args:
            sale_id: UUID de la venta.
            user_id: Usuario que anula.
            authorized_by_user_id: Administrador que autorizó la anulación.

        Raises:
            ValueError: Si la venta no existe o ya está anulada.
        """
        try:
            row = self._session.execute(
                sales_table.select()
                .where(sales_table.c.id == str(sale_id))
                .with_for_update()
            ).fetchone()
            if row is None:
                raise ValueError(f"Venta {sale_id} no encontrada.")
            if row.is_cancelled:
                raise ValueError(f"La venta {sale_id} ya está anulada.")

            now = datetime.now()
            items = [
                SaleItem(
                    variant_id=r.variant_id,
                    quantity=Decimal(str(r.quantity)),
                    price_at_sale=Decimal(str(r.price_at_sale)),
                    cost_at_sale=Decimal(str(r.cost_at_sale)),
                )
                for r in self._session.execute(
                    sale_items_table.select().where(
                        sale_items_table.c.sale_id == str(sale_id)
                    )
                ).fetchall()
            ]
            self._session.execute(
                sales_table.update()
                .where(sales_table.c.id == str(sale_id))
                .values(
                    is_cancelled=True,
                    cancelled_at=now,
                    cancelled_by_user_id=user_id,
                    cancel_authorized_by_user_id=authorized_by_user_id,
                )
            )
            self._apply_stock(
                items,
                sign=Decimal("1"),
                movement_type=MovementType.SALE_CANCEL,
                note=f"Anulación venta {sale_id}",
                when=now,
                user_id=user_id,
            )
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise

    # ------------------------------------------------------------------
    # Consultas
    # ------------------------------------------------------------------

    @staticmethod
    def _row_to_sale(row, items=None, payments=None) -> Sale:
        """Construye ``Sale`` desde una fila de ``sales``.

        Args:
            row: Fila de la tabla ``sales``.
            items: Ítems ya cargados (opcional).
            payments: Pagos ya cargados (opcional).

        Returns:
            Sale con ``total_snapshot``.
        """
        return Sale(
            cash_close_id=row.cash_close_id,
            items=items or [],
            payments=payments or [],
            timestamp=row.timestamp,
            id=UUID(row.id),
            total_snapshot=Decimal(str(row.total_amount)),
            is_cancelled=bool(row.is_cancelled),
            cancelled_at=row.cancelled_at,
            user_id=row.user_id,
            cancelled_by_user_id=row.cancelled_by_user_id,
            cancel_authorized_by_user_id=row.cancel_authorized_by_user_id,
        )

    def _load_payments(self, sale_ids: list[str]) -> dict[str, list[SalePayment]]:
        """Carga los pagos de varias ventas en una sola query.

        Args:
            sale_ids: UUIDs como string.

        Returns:
            ``{sale_id: [SalePayment, ...]}``.
        """
        if not sale_ids:
            return {}
        result: dict[str, list[SalePayment]] = defaultdict(list)
        rows = self._session.execute(
            sale_payments_table.select()
            .where(sale_payments_table.c.sale_id.in_(sale_ids))
            .order_by(sale_payments_table.c.id)
        ).fetchall()
        for r in rows:
            result[r.sale_id].append(
                SalePayment(
                    payment_method_id=r.payment_method_id,
                    amount=Decimal(str(r.amount)),
                    id=r.id,
                )
            )
        return result

    def list_by_date_range(self, start: datetime, end: datetime) -> list[Sale]:
        """Lista ventas en ``[start, end)`` con pagos (sin ítems).

        Args:
            start: Inicio (inclusivo).
            end: Fin (exclusivo).

        Returns:
            Ventas ordenadas por timestamp descendente.
        """
        rows = self._session.execute(
            sales_table.select()
            .where(sales_table.c.timestamp >= start)
            .where(sales_table.c.timestamp < end)
            .order_by(sales_table.c.timestamp.desc())
        ).fetchall()
        payments = self._load_payments([r.id for r in rows])
        return [self._row_to_sale(r, payments=payments.get(r.id, [])) for r in rows]

    def get_daily_totals(self, day: date) -> dict[str, Decimal]:
        """Totales cobrados del día por código de medio (sin anuladas).

        Args:
            day: Fecha.

        Returns:
            ``{code: total}``.
        """
        start = datetime.combine(day, datetime.min.time())
        end = datetime.combine(day, datetime.max.time())
        rows = self._session.execute(
            select(
                payment_methods_table.c.code,
                func.sum(sale_payments_table.c.amount).label("total"),
            )
            .select_from(sale_payments_table)
            .join(sales_table, sale_payments_table.c.sale_id == sales_table.c.id)
            .join(
                payment_methods_table,
                sale_payments_table.c.payment_method_id == payment_methods_table.c.id,
            )
            .where(sales_table.c.timestamp.between(start, end))
            .where(sales_table.c.is_cancelled.is_(False))
            .group_by(payment_methods_table.c.code)
        ).fetchall()
        return {r.code: Decimal(str(r.total)) for r in rows}

    def get_sale_items_detail(self, sale_id: UUID) -> list[dict]:
        """Detalle de ítems con nombre de producto y presentación.

        Args:
            sale_id: UUID de la venta.

        Returns:
            Lista de dicts con ``variant_id``, ``product_name``, ``label``,
            ``unit``, ``quantity``, ``price_at_sale``, ``subtotal``.
        """
        rows = self._session.execute(
            select(
                sale_items_table.c.variant_id,
                products_table.c.name.label("product_name"),
                product_variants_table.c.label,
                product_variants_table.c.unit,
                sale_items_table.c.quantity,
                sale_items_table.c.price_at_sale,
            )
            .join(
                product_variants_table,
                sale_items_table.c.variant_id == product_variants_table.c.id,
            )
            .join(products_table, product_variants_table.c.product_id == products_table.c.id)
            .where(sale_items_table.c.sale_id == str(sale_id))
            .order_by(sale_items_table.c.id)
        ).fetchall()

        detail = []
        for r in rows:
            quantity = Decimal(str(r.quantity))
            price = Decimal(str(r.price_at_sale))
            detail.append(
                {
                    "variant_id": r.variant_id,
                    "product_name": r.product_name,
                    "label": r.label,
                    "unit": r.unit,
                    "quantity": quantity,
                    "price_at_sale": price,
                    "subtotal": (price * quantity).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    ),
                }
            )
        return detail
