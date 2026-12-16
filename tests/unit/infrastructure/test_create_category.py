"""Tests de ``POST /api/categories``: nombre duplicado y reactivación de una dada de baja."""

from typing import Optional

import pytest
from fastapi import HTTPException

from backend_trade_manager.domain.models.category import Category
from backend_trade_manager.infrastructure.web.routers.admin import CategoryRequest, create_category


class _InMemoryCategoryRepo:
    """Categorías en memoria con búsqueda por nombre sin distinguir mayúsculas."""

    def __init__(self, categories: list[Category]) -> None:
        self._by_id = {c.id: c for c in categories}

    def get_by_name(self, name: str) -> Optional[Category]:
        normalized = name.strip().lower()
        return next((c for c in self._by_id.values() if c.name.lower() == normalized), None)

    def save(self, category: Category) -> Category:
        if category.id is None:
            category.id = max(self._by_id, default=0) + 1
        self._by_id[category.id] = category
        return category


class _FakeSession:
    """Sesión que solo registra commit/rollback."""

    def commit(self) -> None:
        pass

    def rollback(self) -> None:
        pass


def _create(repo: _InMemoryCategoryRepo, name: str):
    return create_category(CategoryRequest(name=name), session=_FakeSession(), category_repo=repo, _auth={})


def test_create_category_rejects_active_duplicate_and_reactivates_inactive() -> None:
    repo = _InMemoryCategoryRepo(
        [Category(name="Bebidas", id=1), Category(name="Golosinas", is_active=False, id=2)]
    )

    with pytest.raises(HTTPException) as exc_info:
        _create(repo, " bebidas ")
    assert exc_info.value.status_code == 400

    reactivated = _create(repo, "golosinas")
    assert (reactivated.id, reactivated.is_active) == (2, True)

    created = _create(repo, "Lácteos")
    assert (created.id, created.name, created.is_active) == (3, "Lácteos", True)
