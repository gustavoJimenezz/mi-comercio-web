"""Entidades de dominio Product y ProductVariant.

``Product`` es la ficha de catálogo (nombre, categoría) y agrupa una o más
``ProductVariant``: la unidad vendible real (SKU) con código de barras,
unidad de medida, costo, margen y stock propios.

Este modelo sirve para cualquier rubro:
- Kiosco / almacén: un producto con una única variante "Estándar".
- Indumentaria / ferretería: un producto con N variantes (talle, medida).
- Verdulería / fiambrería: variantes con unidad ``KG`` y cantidades fraccionarias.

Python puro, sin dependencias de SQLAlchemy. El mapeo ORM es imperativo y
vive en ``infrastructure/persistence/``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional

from .price import Price
from .unit import DEFAULT_UNIT, normalize_unit, to_quantity, validate_quantity

DEFAULT_VARIANT_LABEL = "Estándar"
_MAX_LABEL_LENGTH = 150
_MAX_BARCODE_LENGTH = 50
_MAX_PRODUCT_NAME_LENGTH = 250


@dataclass
class ProductVariant:
    """Presentación vendible de un producto (SKU).

    Attributes:
        product_id: FK al producto padre (None antes de persistir el producto).
        label: Descripción de la presentación (ej: "Estándar", "500 g", "Talle M").
        barcode: Código de barras (opcional; único si se informa).
        unit: Unidad de medida (``UN``, ``KG``, ``LT``…).
        current_cost: Último costo de compra.
        margin_percent: Porcentaje de ganancia aplicado sobre el costo.
        stock: Existencia actual (3 decimales).
        min_stock: Umbral de alerta de stock crítico (3 decimales).
        is_active: False si la variante fue dada de baja (soft delete).
        id: PK asignada por la DB.

    Examples:
        >>> v = ProductVariant(product_id=1, current_cost=Decimal("250"), margin_percent=Decimal("35"))
        >>> v.current_price.amount
        Decimal('337.50')
    """

    product_id: Optional[int] = None
    label: str = DEFAULT_VARIANT_LABEL
    barcode: Optional[str] = None
    unit: str = DEFAULT_UNIT
    current_cost: Decimal = Decimal("0.00")
    margin_percent: Decimal = Decimal("30")
    stock: Decimal = Decimal("0.000")
    min_stock: Decimal = Decimal("0.000")
    is_active: bool = True
    id: Optional[int] = field(default=None, compare=False)

    def __post_init__(self) -> None:
        """Normaliza y valida los invariantes de la variante.

        Raises:
            ValueError: Si algún campo viola las reglas de negocio.
        """
        self.label = (self.label or "").strip() or DEFAULT_VARIANT_LABEL
        if len(self.label) > _MAX_LABEL_LENGTH:
            raise ValueError(
                f"La descripción de la variante no puede superar {_MAX_LABEL_LENGTH} caracteres."
            )
        if self.barcode is not None:
            self.barcode = self.barcode.strip() or None
        if self.barcode is not None and len(self.barcode) > _MAX_BARCODE_LENGTH:
            raise ValueError(
                f"El código de barras no puede superar {_MAX_BARCODE_LENGTH} caracteres."
            )
        self.unit = normalize_unit(self.unit)
        if self.current_cost < Decimal("0"):
            raise ValueError(f"El costo no puede ser negativo: {self.current_cost}")
        if self.margin_percent < Decimal("0"):
            raise ValueError(f"El margen no puede ser negativo: {self.margin_percent}")
        self.stock = to_quantity(self.stock)
        self.min_stock = to_quantity(self.min_stock)
        if self.min_stock < Decimal("0"):
            raise ValueError(f"El stock mínimo no puede ser negativo: {self.min_stock}")

    @property
    def current_price(self) -> Price:
        """Precio de venta vigente por unidad de medida (costo × (1 + margen)).

        Returns:
            Price con el precio de venta calculado.
        """
        return Price(self.current_cost).apply_margin(self.margin_percent)

    @property
    def is_low_stock(self) -> bool:
        """Indica si la existencia está en nivel crítico.

        Returns:
            True si ``stock <= min_stock``.
        """
        return self.stock <= self.min_stock

    def update_cost(self, new_cost: Decimal) -> None:
        """Actualiza el costo de la variante.

        No registra historial: lo hace el repositorio/caso de uso.

        Args:
            new_cost: Nuevo costo de compra.

        Raises:
            ValueError: Si el costo es negativo.
        """
        if new_cost < Decimal("0"):
            raise ValueError(f"El costo no puede ser negativo: {new_cost}")
        self.current_cost = new_cost

    def update_margin(self, new_margin: Decimal) -> None:
        """Actualiza el margen de ganancia.

        Args:
            new_margin: Nuevo porcentaje de margen.

        Raises:
            ValueError: Si el margen es negativo.
        """
        if new_margin < Decimal("0"):
            raise ValueError(f"El margen no puede ser negativo: {new_margin}")
        self.margin_percent = new_margin

    def validate_quantity(self, quantity: Decimal | int | str) -> Decimal:
        """Valida una cantidad según la unidad de la variante.

        Args:
            quantity: Cantidad solicitada.

        Returns:
            Cantidad cuantizada a 3 decimales.

        Raises:
            ValueError: Si no es positiva o es fraccionaria en unidad discreta.
        """
        return validate_quantity(self.unit, quantity)

    def decrement_stock(self, quantity: Decimal | int | str) -> None:
        """Descuenta stock (venta).

        Args:
            quantity: Cantidad a descontar.

        Raises:
            ValueError: Si la cantidad es inválida o el stock es insuficiente.
        """
        qty = self.validate_quantity(quantity)
        if self.stock < qty:
            raise ValueError(
                f"Stock insuficiente: disponible={self.stock}, requerido={qty}"
            )
        self.stock -= qty

    def increment_stock(self, quantity: Decimal | int | str) -> None:
        """Incrementa stock (reposición o anulación de venta).

        Args:
            quantity: Cantidad a agregar.

        Raises:
            ValueError: Si la cantidad es inválida.
        """
        self.stock += self.validate_quantity(quantity)


@dataclass
class Product:
    """Ficha de catálogo que agrupa una o más variantes vendibles.

    Attributes:
        name: Nombre del producto (máx. 250 caracteres).
        category_id: FK opcional a la categoría.
        is_active: False si el producto fue dado de baja (soft delete).
        variants: Presentaciones del producto (al menos una).
        id: PK asignada por la DB.
    """

    name: str
    category_id: Optional[int] = None
    is_active: bool = True
    variants: list[ProductVariant] = field(default_factory=list)
    id: Optional[int] = field(default=None, compare=False)

    def __post_init__(self) -> None:
        """Valida los invariantes del producto.

        Raises:
            ValueError: Si el nombre es inválido.
        """
        if not self.name or not self.name.strip():
            raise ValueError("El nombre del producto no puede estar vacío.")
        self.name = self.name.strip()
        if len(self.name) > _MAX_PRODUCT_NAME_LENGTH:
            raise ValueError(
                f"El nombre del producto no puede superar {_MAX_PRODUCT_NAME_LENGTH} caracteres."
            )

    @property
    def active_variants(self) -> list[ProductVariant]:
        """Variantes vigentes (no dadas de baja).

        Returns:
            Lista de variantes con ``is_active=True``.
        """
        return [v for v in self.variants if v.is_active]

    def validate_has_variants(self) -> None:
        """Verifica que el producto tenga al menos una variante activa.

        Raises:
            ValueError: Si no hay variantes activas.
        """
        if self.is_active and not self.active_variants:
            raise ValueError("Un producto activo debe tener al menos una variante activa.")

    def add_variant(self, variant: ProductVariant) -> None:
        """Agrega una variante al producto.

        Args:
            variant: Variante a agregar.

        Raises:
            ValueError: Si ya existe otra variante con el mismo código de barras.
        """
        if variant.barcode is not None and any(
            v.barcode == variant.barcode for v in self.variants
        ):
            raise ValueError(
                f"El código de barras '{variant.barcode}' ya está asignado a otra variante del producto."
            )
        variant.product_id = self.id
        self.variants.append(variant)

    def deactivate(self) -> None:
        """Da de baja el producto y todas sus variantes (soft delete)."""
        self.is_active = False
        for variant in self.variants:
            variant.is_active = False
