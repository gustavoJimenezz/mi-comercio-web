"""Puertos de salida: persistencia del catálogo (productos y variantes).

``ProductRepository`` gestiona el agregado ``Product`` (ficha + variantes).
``VariantRepository`` expone las consultas que usa el POS sobre la unidad
vendible (``ProductVariant``): búsqueda por código, por nombre y por id.

El dominio solo conoce estos Protocols; nunca importa SQLAlchemy ni MariaDB.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Protocol, runtime_checkable

from backend_trade_manager.domain.models.product import Product, ProductVariant


@dataclass(frozen=True)
class VariantView:
    """Variante acompañada de los datos de su producto (read model del POS).

    Attributes:
        variant: Variante vendible.
        product_name: Nombre del producto padre.
        category_id: Categoría del producto padre.
        category_name: Nombre de esa categoría (None si no tiene).
    """

    variant: ProductVariant
    product_name: str
    category_id: Optional[int] = None
    category_name: Optional[str] = None

    @property
    def display_name(self) -> str:
        """Nombre para mostrar: producto + presentación (si no es la estándar).

        Returns:
            Ej: "Yerba Playadito" o "Remera básica — Talle M".
        """
        from backend_trade_manager.domain.models.product import DEFAULT_VARIANT_LABEL

        if self.variant.label == DEFAULT_VARIANT_LABEL:
            return self.product_name
        return f"{self.product_name} — {self.variant.label}"


@runtime_checkable
class ProductRepository(Protocol):
    """Puerto de persistencia del agregado Product (con sus variantes)."""

    def get_by_id(self, product_id: int) -> Optional[Product]:
        """Busca un producto (con variantes) por su PK.

        Args:
            product_id: PK del producto.

        Returns:
            Product o None si no existe.
        """
        ...

    def save(self, product: Product, user_id: Optional[int] = None) -> Product:
        """Persiste el producto y sus variantes (INSERT o UPDATE).

        Si cambia el ``current_cost`` de una variante existente, la
        implementación registra el cambio en ``price_history``.

        Args:
            product: Agregado a persistir.
            user_id: Usuario que hace el cambio (queda en ``price_history``).

        Returns:
            Product con ids asignados.

        Raises:
            ValueError: Si un código de barras ya está en uso.
        """
        ...

    def get_variants_by_barcodes(self, barcodes: list[str]) -> dict[str, ProductVariant]:
        """Carga en lote las variantes (activas o no) con esos códigos de barras.

        Args:
            barcodes: Códigos a buscar.

        Returns:
            ``{barcode: ProductVariant}`` solo para los existentes.
        """
        ...

    def save_variant(
        self, variant: ProductVariant, user_id: Optional[int] = None
    ) -> ProductVariant:
        """Persiste una variante suelta (registra ``price_history`` si cambió el costo).

        Args:
            variant: Variante con ``product_id`` asignado.
            user_id: Usuario que hace el cambio (queda en ``price_history``).

        Returns:
            Variante con id asignado.

        Raises:
            ValueError: Si el código de barras ya está en uso.
        """
        ...

    def list_all(self, include_inactive: bool = False) -> list[Product]:
        """Lista los productos del catálogo ordenados por nombre.

        Args:
            include_inactive: Si True, incluye productos dados de baja.

        Returns:
            Lista de Product con sus variantes.
        """
        ...


@runtime_checkable
class VariantRepository(Protocol):
    """Puerto de consulta de variantes vendibles (POS)."""

    def get_by_id(self, variant_id: int, lock: bool = False) -> Optional[VariantView]:
        """Busca una variante por PK.

        Args:
            variant_id: PK de la variante.
            lock: Si True, bloquea la fila hasta el fin de la transacción.

        Returns:
            VariantView o None si no existe.
        """
        ...

    def get_by_barcode(self, barcode: str) -> Optional[VariantView]:
        """Busca una variante activa por código de barras exacto.

        Args:
            barcode: Código de barras.

        Returns:
            VariantView o None si no existe.
        """
        ...

    def search_by_name(self, query: str) -> list[VariantView]:
        """Busca variantes activas por código, nombre, presentación o categoría.

        Tolera mayúsculas, acentos, palabras en cualquier orden, prefijos y
        errores de tipeo. Meta de performance: < 50 ms con 5.000 registros.

        Args:
            query: Texto parcial.

        Returns:
            Hasta 50 variantes ordenadas por relevancia.
        """
        ...

    def search_by_barcode(self, query: str) -> list[VariantView]:
        """Busca variantes activas por coincidencia parcial de código de barras.

        Args:
            query: Dígitos parciales.

        Returns:
            Hasta 50 variantes.
        """
        ...

    def list_low_stock(self) -> list[VariantView]:
        """Lista variantes activas con ``stock <= min_stock``.

        Returns:
            Variantes en nivel crítico.
        """
        ...
