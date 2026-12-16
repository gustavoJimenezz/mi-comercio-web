"""Test del ranking aproximado del buscador del POS."""

from backend_trade_manager.infrastructure.persistence.search.text_matching import (
    SearchFields,
    rank_candidates,
)

CATALOG = {
    1: SearchFields("Coca Cola", "500 ml", "Bebidas", "7790895000997"),
    2: SearchFields("Agua Mineral Villavicencio", "1.5 L", "Bebidas", "7798062540017"),
    3: SearchFields("Alfajor Jorgito", "Estándar", "Golosinas", "7790040613805"),
    4: SearchFields("Chupetín Pico Dulce", "Estándar", "Golosinas", "7790580120052"),
    5: SearchFields("Chocolate Milka", "100 g", "Chocolates", "7622300489434"),
    6: SearchFields("Galletitas Oreo", "118 g", "Galletitas", "7622300830151"),
    7: SearchFields("Papas Lays", "85 g", "Snacks", "7790310981191"),
    8: SearchFields("Azúcar Ledesma", "1 kg", "Almacén", None),
    9: SearchFields("Yerba Playadito", "500 g", None, "7798049540016"),
    10: SearchFields("Cola de pescado", "Estándar", "Varios", None),
}


def _search(query: str) -> list[int]:
    """Rankea el catálogo de prueba contra la consulta."""
    return rank_candidates(query, CATALOG.items(), limit=50)


def test_buscador_coincide_por_nombre_categoria_codigo_y_tolera_errores() -> None:
    # Nombre en cualquier orden: "cola coca" prioriza Coca Cola sobre "Cola de pescado".
    assert _search("cola coca") == [1]
    assert _search("cola")[0] in (1, 10)
    # Error de tipeo y acentos.
    assert _search("alfajr") == [3]
    assert _search("chocolte milka") == [5]
    assert _search("AZUCAR") == [8]
    # Categoría (prefijo): golosinas y chocolates.
    assert set(_search("golosina")) == {3, 4}
    assert _search("choco")[0] == 5
    # Código exacto primero; código parcial por prefijo.
    assert _search("7790040613805")[0] == 3
    assert set(_search("7622300")) == {5, 6}
    # Texto sin relación no devuelve nada.
    assert _search("tornillo") == []
