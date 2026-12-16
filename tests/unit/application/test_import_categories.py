"""Tests de la importación masiva de categorías."""

from typing import Optional

from backend_trade_manager.application.use_cases.import_categories import CategoryImportRow, ImportCategories
from backend_trade_manager.domain.models.category import Category


class _InMemoryCategoryRepo:
    """Categorías en memoria."""

    def __init__(self, categories: list[Category]) -> None:
        self._by_id = {c.id: c for c in categories}

    def list_all(self, include_inactive: bool = False) -> list[Category]:
        return [c for c in self._by_id.values() if include_inactive or c.is_active]

    def get_by_name(self, name: str) -> Optional[Category]:
        return None

    def save(self, category: Category) -> Category:
        if category.id is None:
            category.id = max(self._by_id, default=0) + 1
        self._by_id[category.id] = category
        return category


def test_import_creates_reactivates_and_skips() -> None:
    repo = _InMemoryCategoryRepo(
        [Category(name="Bebidas", id=1), Category(name="Lácteos", is_active=False, id=2)]
    )
    names = ["BEBIDAS", "lacteos", "Golosinas", "", "golosinas ", "x" * 101]
    rows = [CategoryImportRow(row_number=i + 2, name=n) for i, n in enumerate(names)]

    result = ImportCategories(repo).execute(rows)

    assert (result.created, result.reactivated, result.unchanged) == (1, 1, 1)
    assert [(s.row_number, s.reason) for s in result.skipped] == [
        (6, "Repetida en el archivo (fila 4)."),
        (7, "El nombre de la categoría no puede superar 100 caracteres."),
    ]
    assert sorted(c.name for c in repo.list_all()) == ["Bebidas", "Golosinas", "Lácteos"]
