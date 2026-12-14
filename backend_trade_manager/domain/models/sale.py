"""Entidades de dominio Sale, SaleItem y SalePayment.

Una ``Sale`` es la cabecera de la transacción. Cada ``SaleItem`` referencia
una variante vendida con precio y costo fijados al momento de la venta, y
cada ``SalePayment`` registra cuánto se cobró con cada medio de pago.

Reglas críticas:
- ``price_at_sale`` y ``cost_at_sale`` son inmutables; nunca se recalculan.
- La suma de los pagos debe ser exactamente igual al total de la venta
  (el vuelto en efectivo no se persiste).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID, uuid4

from .price import Price
from .unit import to_quantity


@dataclass(frozen=True)
class SaleItem:
    """Línea de detalle de una venta.

    Attributes:
        variant_id: FK a la variante vendida.
        quantity: Cantidad vendida (3 decimales; fraccionaria si la unidad lo admite).
        price_at_sale: Precio unitario al momento de la venta (inmutable).
        cost_at_sale: Costo unitario al momento de la venta (inmutable).
        id: PK asignada por la DB.

    Examples:
        >>> item = SaleItem(variant_id=1, quantity=Decimal("0.350"), price_at_sale=Decimal("8000"), cost_at_sale=Decimal("5000"))
        >>> item.subtotal.amount
        Decimal('2800.00')
    """

    variant_id: int
    quantity: Decimal
    price_at_sale: Decimal
    cost_at_sale: Decimal = Decimal("0.00")
    id: Optional[int] = field(default=None, compare=False)

    def __post_init__(self) -> None:
        """Valida los invariantes del ítem.

        Raises:
            ValueError: Si la cantidad, el precio o el costo son inválidos.
        """
        object.__setattr__(self, "quantity", to_quantity(self.quantity))
        if self.quantity <= Decimal("0"):
            raise ValueError(f"La cantidad debe ser mayor a cero: {self.quantity}")
        if self.price_at_sale < Decimal("0"):
            raise ValueError(
                f"El precio al momento de venta no puede ser negativo: {self.price_at_sale}"
            )
        if self.cost_at_sale < Decimal("0"):
            raise ValueError(
                f"El costo al momento de venta no puede ser negativo: {self.cost_at_sale}"
            )

    @property
    def subtotal(self) -> Price:
        """Subtotal del ítem (precio × cantidad, ROUND_HALF_UP a centavos).

        Returns:
            Price con el subtotal.
        """
        return Price(self.price_at_sale) * self.quantity

    @property
    def cost_subtotal(self) -> Price:
        """Costo total del ítem (costo × cantidad).

        Returns:
            Price con el costo del ítem.
        """
        return Price(self.cost_at_sale) * self.quantity


@dataclass(frozen=True)
class SalePayment:
    """Monto cobrado con un medio de pago dentro de una venta.

    Attributes:
        payment_method_id: FK al medio de pago.
        amount: Monto cobrado (> 0).
        id: PK asignada por la DB.
    """

    payment_method_id: int
    amount: Decimal
    id: Optional[int] = field(default=None, compare=False)

    def __post_init__(self) -> None:
        """Normaliza el monto a centavos y valida que sea positivo.

        Raises:
            ValueError: Si el monto no es positivo.
        """
        object.__setattr__(self, "amount", Price(self.amount).amount)
        if self.amount <= Decimal("0"):
            raise ValueError(f"El monto del pago debe ser mayor a cero: {self.amount}")


@dataclass
class Sale:
    """Cabecera de una transacción de venta.

    Attributes:
        cash_close_id: FK a la sesión de caja en la que se registró.
        items: Ítems vendidos (al menos uno al crear).
        payments: Pagos (al menos uno al crear; suma == total).
        timestamp: Momento de la venta.
        id: UUID de la venta.
        total_snapshot: Total persistido; si se provee (lectura de historial)
            se usa en lugar de recalcular desde ``items``.
        is_cancelled: True si la venta fue anulada.
        cancelled_at: Momento de la anulación.
        user_id: Usuario que registró la venta.
        cancelled_by_user_id: Usuario que la anuló (None si no fue anulada).
        cancel_authorized_by_user_id: Administrador que autorizó la anulación
            (None si la anuló un admin o no fue anulada).
    """

    cash_close_id: int
    items: list[SaleItem] = field(default_factory=list)
    payments: list[SalePayment] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.now)
    id: UUID = field(default_factory=uuid4, compare=False)
    total_snapshot: Optional[Decimal] = field(default=None, compare=False)
    is_cancelled: bool = field(default=False, compare=False)
    cancelled_at: Optional[datetime] = field(default=None, compare=False)
    user_id: Optional[int] = field(default=None, compare=False)
    cancelled_by_user_id: Optional[int] = field(default=None, compare=False)
    cancel_authorized_by_user_id: Optional[int] = field(default=None, compare=False)

    def __post_init__(self) -> None:
        """Valida una venta nueva (sin snapshot): ítems y pagos consistentes.

        Raises:
            ValueError: Si no hay ítems o los pagos no cuadran con el total.
        """
        if self.total_snapshot is None:
            if not self.items:
                raise ValueError("Una venta debe contener al menos un ítem.")
            self.validate_payments()

    @property
    def total_amount(self) -> Price:
        """Total de la venta (snapshot si existe; si no, suma de subtotales).

        Returns:
            Price con el total.
        """
        if self.total_snapshot is not None:
            return Price(self.total_snapshot)
        total = Price("0")
        for item in self.items:
            total = total + item.subtotal
        return total

    @property
    def total_cost(self) -> Price:
        """Costo total de la mercadería vendida (según ``cost_at_sale``).

        Returns:
            Price con el costo total.
        """
        total = Price("0")
        for item in self.items:
            total = total + item.cost_subtotal
        return total

    @property
    def gross_profit(self) -> Decimal:
        """Ganancia bruta de la venta (total − costo; puede ser negativa).

        Returns:
            Decimal con la ganancia bruta.
        """
        return self.total_amount.amount - self.total_cost.amount

    @property
    def paid_amount(self) -> Decimal:
        """Suma de los montos cobrados.

        Returns:
            Decimal con el total cobrado.
        """
        return sum((p.amount for p in self.payments), Decimal("0.00"))

    def validate_payments(self) -> None:
        """Verifica que los pagos cubran exactamente el total y no repitan medio.

        Raises:
            ValueError: Si no hay pagos, hay medios repetidos o la suma difiere.
        """
        if not self.payments:
            raise ValueError("Una venta debe registrar al menos un pago.")
        method_ids = [p.payment_method_id for p in self.payments]
        if len(method_ids) != len(set(method_ids)):
            raise ValueError("No se puede repetir un medio de pago en la misma venta.")
        if self.paid_amount != self.total_amount.amount:
            raise ValueError(
                f"La suma de los pagos ({self.paid_amount}) no coincide con el "
                f"total de la venta ({self.total_amount.amount})."
            )
