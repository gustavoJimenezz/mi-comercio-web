"""Caso de uso: procesar una venta de forma atómica.

Regla crítica: registro de venta (cabecera, ítems, pagos) + descuento de stock
+ movimientos de stock ocurren en una sola transacción (delegada al
``SaleRepository``). El precio y el costo de cada ítem los fija el servidor.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from backend_trade_manager.application.use_cases.errors import NoOpenCashCloseError, NotFoundError
from backend_trade_manager.domain.models.sale import Sale, SaleItem, SalePayment
from backend_trade_manager.domain.ports.cash_repository import CashCloseRepository
from backend_trade_manager.domain.ports.payment_method_repository import PaymentMethodRepository
from backend_trade_manager.domain.ports.product_repository import VariantRepository
from backend_trade_manager.domain.ports.sale_repository import SaleRepository

__all__ = ["NoOpenCashCloseError", "PaymentLine", "ProcessSale", "SaleLine"]


@dataclass(frozen=True)
class SaleLine:
    """Línea solicitada por el cliente (sin precio).

    Attributes:
        variant_id: Variante a vender.
        quantity: Cantidad (Decimal; fraccionaria si la unidad lo admite).
    """

    variant_id: int
    quantity: Decimal


@dataclass(frozen=True)
class PaymentLine:
    """Pago solicitado por el cliente.

    Attributes:
        payment_method_id: Medio de pago.
        amount: Monto cobrado con ese medio.
    """

    payment_method_id: int
    amount: Decimal


class ProcessSale:
    """Crea y persiste una venta con uno o más medios de pago.

    Args:
        sale_repo: Persistencia atómica de ventas.
        variant_repo: Consulta de variantes (con bloqueo de fila).
        payment_method_repo: Medios de pago configurados.
        cash_repo: Sesiones de caja (para obtener la abierta).
    """

    def __init__(
        self,
        sale_repo: SaleRepository,
        variant_repo: VariantRepository,
        payment_method_repo: PaymentMethodRepository,
        cash_repo: CashCloseRepository,
    ) -> None:
        self._sale_repo = sale_repo
        self._variant_repo = variant_repo
        self._payment_method_repo = payment_method_repo
        self._cash_repo = cash_repo

    def execute(
        self, lines: list[SaleLine], payments: list[PaymentLine], *, user_id: int
    ) -> Sale:
        """Valida y persiste la venta.

        Args:
            lines: Ítems solicitados (las líneas repetidas de una variante se suman).
            payments: Pagos; su suma debe igualar el total.
            user_id: Usuario que registra la venta.

        Returns:
            Venta persistida.

        Raises:
            ValueError: Carrito vacío, cantidad inválida para la unidad, stock
                insuficiente, medio de pago inactivo o pagos que no cuadran.
            NotFoundError: Variante o medio de pago inexistente.
            NoOpenCashCloseError: No hay caja abierta.
        """
        if not lines:
            raise ValueError("No se puede procesar una venta con carrito vacío.")

        # Bloquea la caja hasta el commit: un cierre concurrente espera.
        cash_close = self._cash_repo.get_open(lock=True)
        if cash_close is None:
            raise NoOpenCashCloseError(
                "No hay una caja abierta. Abrí la caja antes de registrar ventas."
            )

        requested: dict[int, Decimal] = {}
        for line in lines:
            requested[line.variant_id] = requested.get(line.variant_id, Decimal("0")) + line.quantity

        items: list[SaleItem] = []
        # Orden por id para bloquear filas siempre en el mismo orden (evita deadlocks).
        for variant_id in sorted(requested):
            view = self._variant_repo.get_by_id(variant_id, lock=True)
            if view is None:
                raise NotFoundError(f"Variante id={variant_id} no encontrada.")
            variant = view.variant
            if not variant.is_active:
                raise ValueError(f"'{view.display_name}' está dado de baja.")
            quantity = variant.validate_quantity(requested[variant_id])
            if variant.stock < quantity:
                raise ValueError(
                    f"Stock insuficiente para '{view.display_name}': "
                    f"disponible={variant.stock}, requerido={quantity}"
                )
            items.append(
                SaleItem(
                    variant_id=variant_id,
                    quantity=quantity,
                    price_at_sale=variant.current_price.amount,
                    cost_at_sale=variant.current_cost,
                )
            )

        sale_payments: list[SalePayment] = []
        for payment in payments:
            method = self._payment_method_repo.get_by_id(payment.payment_method_id)
            if method is None:
                raise NotFoundError(
                    f"Medio de pago id={payment.payment_method_id} no encontrado."
                )
            if not method.is_active:
                raise ValueError(f"El medio de pago '{method.name}' está deshabilitado.")
            sale_payments.append(
                SalePayment(payment_method_id=method.id, amount=payment.amount)
            )

        sale = Sale(
            cash_close_id=cash_close.id,
            items=items,
            payments=sale_payments,
            user_id=user_id,
        )
        return self._sale_repo.save(sale)
