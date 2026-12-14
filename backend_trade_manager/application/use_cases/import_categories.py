"""Caso de uso: alta masiva de categorías a partir de una lista de nombres.

Cada nombre se crea si no existe, se reactiva si estaba dado de baja y se deja
igual si ya está activo. La comparación ignora mayúsculas, acentos y espacios
de los extremos, igual que la restricción ``UNIQUE`` de la base.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field

from backend_trade_manager.domain.models.category import Category
from backend_trade_manager.domain.ports.category_repository import CategoryRepository


@dataclass(frozen=True)
class CategoryImportRow:
    """Nombre leído del archivo.

    Attributes:
        row_number: Número de fila en la planilla (la 1 es el encabezado).
        name: Texto de la celda, sin normalizar.
    """

    row_number: int
    name: str


@dataclass(frozen=True)
class SkippedCategoryRow:
    """Fila no importada y el motivo."""

    row_number: int
    name: str
    reason: str


@dataclass
class CategoryImportResult:
    """Resumen de la importación."""

    created: int = 0
    reactivated: int = 0
    unchanged: int = 0
    skipped: list[SkippedCategoryRow] = field(default_factory=list)


def _key(name: str) -> str:
    """Clave de comparación: sin acentos, sin mayúsculas y sin espacios de los extremos."""
    decomposed = unicodedata.normalize("NFKD", name.strip())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).casefold()


class ImportCategories:
    """Crea o reactiva categorías en lote. No hace commit (lo hace el caller).

    Args:
        category_repo: Persistencia de categorías.
    """

    def __init__(self, category_repo: CategoryRepository) -> None:
        self._repo = category_repo

    def execute(self, rows: list[CategoryImportRow]) -> CategoryImportResult:
        """Procesa los nombres en orden.

        Las celdas vacías se ignoran sin reportarse. Los nombres repetidos en el
        archivo y los de más de 100 caracteres se informan en ``skipped``.

        Args:
            rows: Nombres leídos del archivo.

        Returns:
            Cantidades de creadas, reactivadas y sin cambios, más las filas omitidas.

        Raises:
            ValueError: Si la base rechaza un nombre (choque con otra categoría
                que la comparación local no detectó).
        """
        result = CategoryImportResult()
        existing = {_key(c.name): c for c in self._repo.list_all(include_inactive=True)}
        seen: dict[str, int] = {}

        for row in rows:
            name = row.name.strip()
            if not name:
                continue
            key = _key(name)
            if key in seen:
                result.skipped.append(
                    SkippedCategoryRow(row.row_number, name, f"Repetida en el archivo (fila {seen[key]}).")
                )
                continue
            seen[key] = row.row_number

            current = existing.get(key)
            if current is not None and current.is_active:
                result.unchanged += 1
                continue
            try:
                # Al reactivar se conserva el nombre guardado (con sus acentos y mayúsculas).
                category = (
                    Category(name=name) if current is None else Category(name=current.name, id=current.id)
                )
            except ValueError as exc:
                result.skipped.append(SkippedCategoryRow(row.row_number, name, str(exc)))
                continue
            existing[key] = self._repo.save(category)
            if current is None:
                result.created += 1
            else:
                result.reactivated += 1
        return result
