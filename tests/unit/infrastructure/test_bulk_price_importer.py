"""Tests del parseo de listas de precios con columna de precio de venta."""

from decimal import Decimal

from backend_trade_manager.domain.models.price import Price
from backend_trade_manager.infrastructure.importers.bulk_price_importer import (
    BulkPriceImporter,
    ImportSheet,
)

_MAPPING = {
    "barcode": "Código de Barras",
    "name": "Descripción",
    "net_cost": "Precio Costo",
    "sale_price": "Precio Venta",
    "stock": "Existencia",
    "category": "Departamento",
}


def test_sale_price_defines_margin_with_fallbacks_and_warnings() -> None:
    """El precio de venta fija el margen; los casos inválidos usan el global y avisan."""
    sheet = ImportSheet.from_dict(
        {
            "Código de Barras": ["7792200000128", "7790315058201", "7790387800135", "7622201735296", "7790895000001", "7622201735296"],
            "Descripción": ["9 de Oro dulce", "Agua sport", "Te Taragui", "Oreo", "Pepsi", "Tody"],
            "Precio Costo": ["843", "2000", "1300", "1300", "0", "1200"],
            "Precio Venta": ["1210", "1540", "", "1860", "", "1720"],
            "Existencia": ["10", "8", "", "3", "", "3"],
            "Departamento": ["galletas", "bebidas", "despensa", "galletas", "bebidas", "galletas"],
        }
    )

    result = BulkPriceImporter().parse_dataframe(
        sheet, column_mapping=_MAPPING, global_margin=Decimal("40")
    )

    rows = {r.source_row: r for r in result.valid_rows}
    # Precio válido: el margen reconstruye exactamente el precio del archivo.
    assert Price("843").apply_margin(rows[2].margin_percent).amount == Decimal("1210.00")
    # Precio menor al costo y precio vacío: margen global.
    assert rows[3].margin_percent == Decimal("40")
    assert rows[4].margin_percent == Decimal("40")
    assert rows[4].stock is None
    # Costo 0: error, la fila no se importa.
    assert [(e.row_number, e.barcode) for e in result.errors] == [(6, "7790895000001")]

    warnings = {w.row_number: w.reason for w in result.warnings}
    assert set(warnings) == {3, 4, 5}
    assert "menor al costo" in warnings[3]
    assert "Sin precio de venta" in warnings[4]
    assert "Código repetido" in warnings[5] and "fila 7" in warnings[5]
