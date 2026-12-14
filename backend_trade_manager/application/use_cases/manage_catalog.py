"""Casos de uso del catálogo: alta de productos y de variantes.

El stock inicial de una variante nunca se escribe directamente: se registra
como movimiento RESTOCK para que quede auditado. El caller hace commit.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

from backend_trade_manager.application.use_cases.errors import NotFoundError
from backend_trade_manager.domain.models.product import DEFAULT_VARIANT_LABEL, Product, ProductVariant
from backend_trade_manager.domain.models.stock_movement import MovementType, StockMovement
from backend_trade_manager.domain.models.unit import DEFAULT_UNIT, to_quantity
from backend_trade_manager.domain.ports.product_repository import ProductRepository
from backend_trade_manager.domain.ports.stock_movement_repository import StockMovementRepository


def margin_from_price(cost: Decimal, price: Decimal) -> Decimal:
    """Calcula el margen que produce ``price`` a partir de ``cost``.

    Redondea a 4 decimales (``NUMERIC(15,4)``) para que
    ``cost × (1 + margin/100)`` vuelva al mismo centavo con ROUND_HALF_UP.

    Args:
        cost: Costo.
        price: Precio final deseado.

    Returns:
        Margen porcentual.

    Raises:
        ValueError: Si el precio es negativo.
    """
    if price < 0:
        raise ValueError("El precio final no puede ser negativo.")
    if cost == 0:
        return Decimal("0.0000")
    margin = ((price / cost) - Decimal("1")) * Decimal("100")
    return margin.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class VariantInput:
    """Datos de alta de una variante.

    Attributes:
        current_cost: Costo de compra.
        margin_percent: Margen (ignorado si se informa ``final_price``).
        final_price: Precio final deseado (tiene prioridad sobre el margen).
        label: Presentación.
        barcode: Código de barras opcional.
        unit: Unidad de medida.
        min_stock: Stock mínimo.
        initial_stock: Stock inicial (se registra como RESTOCK).
    """

    current_cost: Decimal
    margin_percent: Decimal = Decimal("30")
    final_price: Optional[Decimal] = None
    label: str = DEFAULT_VARIANT_LABEL
    barcode: Optional[str] = None
    unit: str = DEFAULT_UNIT
    min_stock: Decimal = Decimal("0")
    initial_stock: Decimal = Decimal("0")

    def build(self, product_id: Optional[int] = None) -> ProductVariant:
        """Construye la variante (con stock 0; el inicial va por movimiento).

        Args:
            product_id: Producto padre.

        Returns:
            ProductVariant validada.
        """
        margin = (
            margin_from_price(self.current_cost, self.final_price)
            if self.final_price is not None
            else self.margin_percent
        )
        variant = ProductVariant(
            product_id=product_id,
            label=self.label,
            barcode=self.barcode,
            unit=self.unit,
            current_cost=self.current_cost,
            margin_percent=margin,
            min_stock=self.min_stock,
        )
        if to_quantity(self.initial_stock) < 0:
            raise ValueError("El stock inicial no puede ser negativo.")
        if self.initial_stock:
            variant.validate_quantity(self.initial_stock)
        return variant


class _CatalogUseCase:
    """Base con el registro del stock inicial.

    Args:
        product_repo: Repositorio de productos.
        movement_repo: Repositorio de movimientos de stock.
    """

    def __init__(
        self,
        product_repo: ProductRepository,
        movement_repo: StockMovementRepository,
    ) -> None:
        self._product_repo = product_repo
        self._movement_repo = movement_repo

    def _register_initial_stock(
        self, variant: ProductVariant, quantity: Decimal, user_id: int
    ) -> None:
        """Registra el stock inicial como RESTOCK.

        Args:
            variant: Variante ya persistida (con id).
            quantity: Stock inicial.
            user_id: Usuario que da de alta la variante.
        """
        qty = to_quantity(quantity)
        if qty > 0:
            self._movement_repo.record(
                StockMovement(
                    variant_id=variant.id,
                    movement_type=MovementType.RESTOCK,
                    quantity_delta=qty,
                    note="Stock inicial",
                    user_id=user_id,
                )
            )
            variant.stock = variant.stock + qty


class CreateProduct(_CatalogUseCase):
    """Da de alta un producto con una o más variantes."""

    def execute(
        self,
        name: str,
        variants: list[VariantInput],
        category_id: Optional[int] = None,
        *,
        user_id: int,
    ) -> Product:
        """Crea el producto.

        Args:
            name: Nombre del producto.
            variants: Variantes (al menos una).
            category_id: Categoría opcional.
            user_id: Usuario que da de alta el producto.

        Returns:
            Producto persistido.

        Raises:
            ValueError: Datos inválidos o código de barras duplicado.
        """
        if not variants:
            raise ValueError("El producto debe tener al menos una variante.")
        product = Product(name=name, category_id=category_id)
        built = [(spec, spec.build()) for spec in variants]
        for _, variant in built:
            product.add_variant(variant)
        self._product_repo.save(product, user_id)
        for spec, variant in built:
            self._register_initial_stock(variant, spec.initial_stock, user_id)
        return product


class AddVariant(_CatalogUseCase):
    """Agrega una variante a un producto existente."""

    def execute(self, product_id: int, spec: VariantInput, *, user_id: int) -> ProductVariant:
        """Agrega la variante.

        Args:
            product_id: Producto padre.
            spec: Datos de la variante.
            user_id: Usuario que agrega la variante.

        Returns:
            Variante persistida.

        Raises:
            NotFoundError: Si el producto no existe.
            ValueError: Datos inválidos o código de barras duplicado.
        """
        product = self._product_repo.get_by_id(product_id)
        if product is None:
            raise NotFoundError(f"Producto id={product_id} no encontrado.")
        variant = spec.build(product_id=product.id)
        product.add_variant(variant)
        self._product_repo.save(product, user_id)
        self._register_initial_stock(variant, spec.initial_stock, user_id)
        return variant
