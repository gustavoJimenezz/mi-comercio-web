"""Caso de uso: importación masiva de listas de precios de proveedores.

DTOs:
    ProductImportRow  — fila validada lista para persistir.
    ImportRowError    — error de validación de una fila (no aborta el lote).
    ImportResult      — resultado agregado de la operación.

La validación de esquema y filas ocurre en ``BulkPriceImporter``
(infraestructura). Este caso de uso depende solo de puertos:

    1. Carga en lote las variantes existentes por código de barras.
    2. Código nuevo → crea Product + variante (stock inicial como RESTOCK).
    3. Código existente → actualiza costo/margen/mínimo/categoría; el cambio
       de costo queda en ``price_history`` y la diferencia de stock (si la
       columna vino informada) como movimiento ADJUSTMENT "Importación".

No hace commit: el caller confirma la transacción completa (todo o nada).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import TYPE_CHECKING, Optional

from backend_trade_manager.application.use_cases.manage_catalog import CreateProduct, VariantInput
from backend_trade_manager.domain.models.product import DEFAULT_VARIANT_LABEL
from backend_trade_manager.domain.models.stock_movement import MovementType, StockMovement
from backend_trade_manager.domain.models.unit import DEFAULT_UNIT, to_quantity
from backend_trade_manager.domain.ports.product_repository import ProductRepository
from backend_trade_manager.domain.ports.stock_movement_repository import StockMovementRepository

if TYPE_CHECKING:
    from backend_trade_manager.domain.ports.category_repository import CategoryRepository


@dataclass
class ProductImportRow:
    """DTO de una fila ya validada del CSV/Excel del proveedor.

    Attributes:
        barcode: Código de barras EAN-13 del producto.
        name: Nombre o descripción del producto.
        cost_price: Costo de compra en ARS (Decimal, siempre > 0).
        margin_percent: Margen de ganancia en porcentaje (ej: 30.00).
        stock: Stock objetivo (None si el archivo no lo informa: no se toca).
        min_stock: Stock mínimo (None si el archivo no lo informa).
        source_row: Número de fila original en el archivo (para trazabilidad).
        category_name: Nombre de categoría (vacío: sin categoría / sin cambios).
        unit: Unidad de medida (solo se aplica a variantes nuevas).
        label: Presentación (solo se aplica a variantes nuevas).
    """

    barcode: str
    name: str
    cost_price: Decimal
    margin_percent: Decimal
    stock: Optional[Decimal]
    min_stock: Optional[Decimal]
    source_row: int
    category_name: str = ""
    unit: str = DEFAULT_UNIT
    label: str = ""


@dataclass
class ImportRowError:
    """Error de validación de una fila del CSV/Excel.

    Un error de fila no aborta el lote; se acumula y se reporta al final.

    Attributes:
        row_number: Número de fila en el archivo original (base 1).
        barcode: Barcode de la fila, si estaba disponible.
        reason: Descripción del error de validación.
    """

    row_number: int
    barcode: str
    reason: str


@dataclass
class ImportResult:
    """Resultado agregado de la importación masiva.

    Attributes:
        inserted: Cantidad de productos nuevos insertados.
        updated: Cantidad de productos existentes actualizados.
        skipped: Cantidad de filas sin cambios (costo idéntico).
        errors: Lista de errores de validación por fila.
    """

    inserted: int = 0
    updated: int = 0
    skipped: int = 0
    errors: list[ImportRowError] = field(default_factory=list)

    @property
    def total_processed(self) -> int:
        """Total de filas procesadas (sin errores)."""
        return self.inserted + self.updated + self.skipped


class UpdateBulkPrices:
    """Upsert masivo del catálogo a partir de filas validadas.

    Args:
        product_repo: Repositorio del catálogo.
        movement_repo: Repositorio de movimientos de stock.
        category_repo: Repositorio de categorías para resolver nombre→id.
    """

    def __init__(
        self,
        product_repo: ProductRepository,
        movement_repo: StockMovementRepository,
        category_repo: Optional[CategoryRepository] = None,
    ) -> None:
        self._product_repo = product_repo
        self._movement_repo = movement_repo
        self._category_repo = category_repo
        self._create_product = CreateProduct(product_repo, movement_repo)

    def execute(self, rows: list[ProductImportRow], *, user_id: int) -> ImportResult:
        """Ejecuta el upsert.

        Args:
            rows: Filas validadas (ante códigos duplicados gana la última).
            user_id: Usuario que inició la importación.

        Returns:
            ImportResult con insertados, actualizados y omitidos.
        """
        result = ImportResult()
        if not rows:
            return result

        rows_by_barcode = {row.barcode: row for row in rows}
        category_map = self._load_category_map()
        existing = self._product_repo.get_variants_by_barcodes(list(rows_by_barcode))

        for barcode, row in rows_by_barcode.items():
            cat_key = row.category_name.strip().lower()
            category_id = category_map.get(cat_key) if cat_key else None
            variant = existing.get(barcode)
            if variant is None:
                self._insert(row, category_id, user_id)
                result.inserted += 1
            elif self._update(variant, row, category_id, user_id):
                result.updated += 1
            else:
                result.skipped += 1
        return result

    def _load_category_map(self) -> dict[str, int]:
        """Mapa ``nombre normalizado → id`` de categorías activas.

        Returns:
            Diccionario de categorías.
        """
        if not self._category_repo:
            return {}
        return {
            c.name.strip().lower(): c.id
            for c in self._category_repo.list_all()
            if c.id is not None
        }

    def _insert(self, row: ProductImportRow, category_id: Optional[int], user_id: int) -> None:
        """Crea producto + variante para un código nuevo.

        Args:
            row: Fila importada.
            category_id: Categoría resuelta.
            user_id: Usuario que inició la importación.
        """
        self._create_product.execute(
            name=row.name,
            category_id=category_id,
            variants=[
                VariantInput(
                    current_cost=row.cost_price,
                    margin_percent=row.margin_percent,
                    label=row.label or DEFAULT_VARIANT_LABEL,
                    barcode=row.barcode,
                    unit=row.unit or DEFAULT_UNIT,
                    min_stock=row.min_stock or Decimal("0"),
                    initial_stock=row.stock or Decimal("0"),
                )
            ],
            user_id=user_id,
        )

    def _update(
        self, variant, row: ProductImportRow, category_id: Optional[int], user_id: int
    ) -> bool:
        """Actualiza una variante existente si algo cambió.

        Args:
            variant: Variante persistida.
            row: Fila importada.
            category_id: Categoría resuelta (None: sin cambios).
            user_id: Usuario que inició la importación.

        Returns:
            True si hubo cambios.
        """
        changed = False
        if variant.current_cost != row.cost_price:
            variant.update_cost(row.cost_price)
            changed = True
        if variant.margin_percent != row.margin_percent:
            variant.update_margin(row.margin_percent)
            changed = True
        if row.min_stock is not None and variant.min_stock != to_quantity(row.min_stock):
            variant.min_stock = to_quantity(row.min_stock)
            changed = True
        if category_id is not None:
            product = self._product_repo.get_by_id(variant.product_id)
            if product is not None and product.category_id != category_id:
                product.category_id = category_id
                changed = True
        if changed:
            self._product_repo.save_variant(variant, user_id)

        if row.stock is not None:
            delta = to_quantity(row.stock) - variant.stock
            if delta != 0:
                self._movement_repo.record(
                    StockMovement(
                        variant_id=variant.id,
                        movement_type=MovementType.ADJUSTMENT,
                        quantity_delta=delta,
                        note="Importación de lista de precios",
                        user_id=user_id,
                    )
                )
                changed = True
        return changed
