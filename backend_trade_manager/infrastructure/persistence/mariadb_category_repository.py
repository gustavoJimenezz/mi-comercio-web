"""Adaptador de infraestructura: implementación MariaDB del puerto CategoryRepository.

Implementa el protocolo ``CategoryRepository`` del dominio usando SQLAlchemy 2.0
Core (sin ORM mapeado). Consistente con el estilo de ``mariadb_product_repository.py``.

La gestión del ciclo de vida de la sesión (commit, rollback, close) es
responsabilidad del caso de uso o del composition root.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend_trade_manager.domain.models.category import Category
from backend_trade_manager.infrastructure.persistence.tables import categories_table


class MariaDbCategoryRepository:
    """Implementación de ``CategoryRepository`` sobre MariaDB + SQLAlchemy 2.0.

    Usa SQLAlchemy Core directamente (sin mapeo imperativo ORM) para mantener
    el ciclo INSERT/SELECT simple y explícito.

    Args:
        session: Sesión SQLAlchemy activa. El repositorio NO hace commit ni
            rollback; solo opera dentro de la transacción abierta.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_name(self, name: str) -> Optional[Category]:
        """Busca una categoría por nombre (case-insensitive, con trim).

        Args:
            name: Nombre a buscar. Se normaliza a ``strip().lower()`` antes
                de comparar contra la DB.

        Returns:
            ``Category`` si existe, ``None`` si no se encuentra.
        """
        normalized = name.strip().lower()
        stmt = select(categories_table).where(
            func.lower(categories_table.c.name) == normalized
        )
        row = self._session.execute(stmt).first()
        if row is None:
            return None
        return Category(name=row.name, is_active=bool(row.is_active), id=row.id)

    def save(self, category: Category) -> Category:
        """Persiste una categoría nueva (INSERT) o actualiza una existente (UPDATE).

        Args:
            category: Entidad a persistir. Si ``category.id`` es None se hace
                INSERT; si tiene id se hace UPDATE.

        Returns:
            La misma entidad con el ``id`` asignado o actualizado.

        Raises:
            ValueError: Si ya existe otra categoría con el mismo nombre.
        """
        try:
            if category.id is None:
                result = self._session.execute(
                    categories_table.insert().values(
                        name=category.name, is_active=category.is_active
                    )
                )
                category.id = result.inserted_primary_key[0]
            else:
                self._session.execute(
                    categories_table.update()
                    .where(categories_table.c.id == category.id)
                    .values(name=category.name, is_active=category.is_active)
                )
            self._session.flush()
        except IntegrityError as exc:
            raise ValueError(
                f"Ya existe una categoría con el nombre '{category.name}'."
            ) from exc
        return category

    def list_all(self, include_inactive: bool = False) -> list[Category]:
        """Retorna las categorías ordenadas por nombre.

        Args:
            include_inactive: Si True, incluye las dadas de baja.

        Returns:
            Lista de ``Category`` (puede ser vacía).
        """
        stmt = select(categories_table).order_by(categories_table.c.name)
        if not include_inactive:
            stmt = stmt.where(categories_table.c.is_active.is_(True))
        rows = self._session.execute(stmt).all()
        return [
            Category(name=row.name, is_active=bool(row.is_active), id=row.id)
            for row in rows
        ]

    def delete(self, category_id: int) -> None:
        """Da de baja una categoría (soft delete: ``is_active = 0``).

        Los productos conservan la referencia; la categoría deja de listarse.

        Args:
            category_id: PK de la categoría.
        """
        self._session.execute(
            categories_table.update()
            .where(categories_table.c.id == category_id)
            .values(is_active=False)
        )
