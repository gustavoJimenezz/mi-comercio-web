"""Adaptadores MariaDB del catálogo: ``ProductRepository`` y ``VariantRepository``.

- ``MariadbProductRepository`` persiste el agregado ``Product`` (ficha +
  variantes) vía ORM imperativo y registra ``price_history`` cuando cambia el
  costo de una variante existente.
- ``MariadbVariantRepository`` resuelve las consultas del POS sobre variantes
  activas (código de barras, FULLTEXT por nombre, stock crítico).

Ninguno hace commit: la transacción la confirma el caller.
Prerequisito: ``configure_mappings()`` invocado al arrancar.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import and_, inspect, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend_trade_manager.domain.models.product import Product, ProductVariant
from backend_trade_manager.domain.ports.product_repository import (
    ProductRepository,
    VariantRepository,
    VariantView,
)
from backend_trade_manager.infrastructure.persistence.search.text_matching import (
    SearchFields,
    rank_candidates,
    tokenize,
)
from backend_trade_manager.infrastructure.persistence.tables import (
    categories_table,
    price_history_table,
)

_SEARCH_LIMIT = 50
# Filas que trae el paso exacto antes de rankear en Python.
_SEARCH_PREFETCH = 200
# Largo mínimo de la consulta para el paso aproximado (tolerante a tipeo).
_FUZZY_MIN_QUERY = 3


class MariadbProductRepository:
    """Implementación de ``ProductRepository`` sobre MariaDB.

    Args:
        session: Sesión SQLAlchemy activa (el caller hace commit/rollback).
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, product_id: int) -> Optional[Product]:
        """Busca un producto (con variantes) por PK.

        Args:
            product_id: PK del producto.

        Returns:
            Product o None.
        """
        return self._session.get(Product, product_id)

    def save(self, product: Product, user_id: Optional[int] = None) -> Product:
        """Persiste el producto y sus variantes; registra cambios de costo.

        Args:
            product: Agregado a persistir.
            user_id: Usuario que hace el cambio (queda en ``price_history``).

        Returns:
            Product con ids asignados.

        Raises:
            ValueError: Si un código de barras ya está en uso o la categoría no existe.
        """
        product.validate_has_variants()
        history = [
            entry
            for variant in product.variants
            if (entry := self._cost_change(variant, user_id)) is not None
        ]
        self._flush(product)
        if history:
            self._session.execute(price_history_table.insert(), history)
        return product

    def save_variant(
        self, variant: ProductVariant, user_id: Optional[int] = None
    ) -> ProductVariant:
        """Persiste una variante suelta; registra cambio de costo si corresponde.

        Args:
            variant: Variante con ``product_id`` asignado.
            user_id: Usuario que hace el cambio (queda en ``price_history``).

        Returns:
            Variante con id asignado.

        Raises:
            ValueError: Si el código de barras ya está en uso.
        """
        if variant.product_id is None:
            raise ValueError("La variante debe pertenecer a un producto.")
        entry = self._cost_change(variant, user_id)
        self._flush(variant)
        if entry is not None:
            self._session.execute(price_history_table.insert().values(**entry))
        return variant

    def _flush(self, obj: object) -> None:
        """Agrega el objeto a la sesión y hace flush traduciendo errores de integridad.

        Args:
            obj: Entidad mapeada.

        Raises:
            ValueError: Ante violación de UNIQUE/FK.
        """
        try:
            self._session.add(obj)
            self._session.flush()
        except IntegrityError as exc:
            self._session.rollback()
            raise ValueError(
                "No se pudo guardar: código de barras duplicado o referencia inexistente."
            ) from exc

    @staticmethod
    def _cost_change(variant: ProductVariant, user_id: Optional[int]) -> Optional[dict]:
        """Detecta si una variante persistida cambió su ``current_cost``.

        Usa el historial de atributos del ORM (valor cargado vs. actual).

        Args:
            variant: Variante a inspeccionar.
            user_id: Usuario que hace el cambio.

        Returns:
            Fila para ``price_history`` o None si no hubo cambio.
        """
        state = inspect(variant)
        if not state.persistent:
            return None
        hist = state.attrs.current_cost.history
        if not hist.deleted:
            return None
        old_cost = Decimal(str(hist.deleted[0]))
        new_cost = Decimal(str(variant.current_cost))
        if old_cost == new_cost:
            return None
        return {
            "variant_id": variant.id,
            "old_cost": old_cost,
            "new_cost": new_cost,
            "updated_at": datetime.now(),
            "user_id": user_id,
        }

    def get_variants_by_barcodes(self, barcodes: list[str]) -> dict[str, ProductVariant]:
        """Carga en lote variantes por código de barras (una query por bloque).

        Args:
            barcodes: Códigos a buscar.

        Returns:
            ``{barcode: ProductVariant}``.
        """
        result: dict[str, ProductVariant] = {}
        unique = list(dict.fromkeys(b for b in barcodes if b))
        for start in range(0, len(unique), 1000):
            chunk = unique[start : start + 1000]
            stmt = select(ProductVariant).where(ProductVariant.barcode.in_(chunk))
            for variant in self._session.execute(stmt).scalars().all():
                result[variant.barcode] = variant
        return result

    def list_all(self, include_inactive: bool = False) -> list[Product]:
        """Lista productos ordenados por nombre.

        Args:
            include_inactive: Si True, incluye productos dados de baja.

        Returns:
            Lista de Product.
        """
        stmt = select(Product).order_by(Product.name)
        if not include_inactive:
            stmt = stmt.where(Product.is_active.is_(True))
        return list(self._session.execute(stmt).scalars().all())


class MariadbVariantRepository:
    """Implementación de ``VariantRepository`` sobre MariaDB.

    Args:
        session: Sesión SQLAlchemy activa.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def _base_query(self, only_active: bool = True):
        """SELECT de variante + datos del producto padre y su categoría.

        Args:
            only_active: Si True, filtra variante y producto activos.

        Returns:
            Statement SQLAlchemy.
        """
        stmt = (
            select(
                ProductVariant,
                Product.name,
                Product.category_id,
                categories_table.c.name,
            )
            .join(Product, ProductVariant.product_id == Product.id)
            .outerjoin(categories_table, Product.category_id == categories_table.c.id)
        )
        if only_active:
            stmt = stmt.where(
                ProductVariant.is_active.is_(True), Product.is_active.is_(True)
            )
        return stmt

    def _fetch(self, stmt) -> list[VariantView]:
        """Ejecuta el statement y construye ``VariantView``.

        Args:
            stmt: Statement de ``_base_query``.

        Returns:
            Lista de VariantView.
        """
        return [
            VariantView(
                variant=row[0],
                product_name=row[1],
                category_id=row[2],
                category_name=row[3],
            )
            for row in self._session.execute(stmt).all()
        ]

    def get_by_id(self, variant_id: int, lock: bool = False) -> Optional[VariantView]:
        """Busca una variante por PK (activa o no).

        Args:
            variant_id: PK.
            lock: Si True, ``SELECT ... FOR UPDATE`` sobre la variante.

        Returns:
            VariantView o None.
        """
        stmt = self._base_query(only_active=False).where(ProductVariant.id == variant_id)
        if lock:
            stmt = stmt.with_for_update(of=ProductVariant)
        rows = self._fetch(stmt)
        return rows[0] if rows else None

    def get_by_barcode(self, barcode: str) -> Optional[VariantView]:
        """Busca una variante activa por código de barras exacto.

        Args:
            barcode: Código.

        Returns:
            VariantView o None.
        """
        rows = self._fetch(self._base_query().where(ProductVariant.barcode == barcode))
        return rows[0] if rows else None

    @staticmethod
    def _fields_of(view: VariantView) -> SearchFields:
        """Textos buscables de una variante.

        Args:
            view: Variante con datos del producto.

        Returns:
            SearchFields para el ranking.
        """
        return SearchFields(
            name=view.product_name,
            label=view.variant.label,
            category=view.category_name,
            barcode=view.variant.barcode,
        )

    def _search_exact(self, query: str, tokens: list[str]) -> list[VariantView]:
        """Paso exacto: cada palabra debe aparecer en nombre, presentación,
        categoría o código (``LIKE %palabra%``); el resultado se rankea.

        Args:
            query: Texto original (para el ranking).
            tokens: Palabras normalizadas de la consulta.

        Returns:
            Hasta 50 variantes ordenadas por relevancia.
        """
        conditions = [
            or_(
                Product.name.icontains(tok, autoescape=True),
                ProductVariant.label.icontains(tok, autoescape=True),
                categories_table.c.name.icontains(tok, autoescape=True),
                ProductVariant.barcode.contains(tok, autoescape=True),
            )
            for tok in tokens
        ]
        views = self._fetch(
            self._base_query()
            .where(and_(*conditions))
            .order_by(Product.name, ProductVariant.label)
            .limit(_SEARCH_PREFETCH)
        )
        by_id = {view.variant.id: view for view in views}
        ranked = rank_candidates(
            query,
            ((vid, self._fields_of(view)) for vid, view in by_id.items()),
            _SEARCH_LIMIT,
        )
        # Si el ranking descarta todo (p. ej. coincidencia a mitad de palabra
        # con menos de 3 letras), se respeta el orden alfabético del SQL.
        if not ranked:
            return views[:_SEARCH_LIMIT]
        return [by_id[vid] for vid in ranked]

    def _search_fuzzy(self, query: str) -> list[VariantView]:
        """Paso aproximado: puntúa todas las variantes activas por similitud
        de trigramas (tolera errores de tipeo) y trae las mejores.

        Args:
            query: Texto original.

        Returns:
            Hasta 50 variantes ordenadas por relevancia.
        """
        light = (
            select(
                ProductVariant.id,
                Product.name,
                ProductVariant.label,
                categories_table.c.name,
                ProductVariant.barcode,
            )
            .join(Product, ProductVariant.product_id == Product.id)
            .outerjoin(categories_table, Product.category_id == categories_table.c.id)
            .where(ProductVariant.is_active.is_(True), Product.is_active.is_(True))
        )
        candidates = (
            (row[0], SearchFields(name=row[1], label=row[2], category=row[3], barcode=row[4]))
            for row in self._session.execute(light).all()
        )
        ranked = rank_candidates(query, candidates, _SEARCH_LIMIT)
        if not ranked:
            return []
        by_id = {
            view.variant.id: view
            for view in self._fetch(self._base_query().where(ProductVariant.id.in_(ranked)))
        }
        return [by_id[vid] for vid in ranked if vid in by_id]

    def search_by_name(self, query: str) -> list[VariantView]:
        """Busca por código, nombre, presentación o categoría, tolerando errores.

        Estrategia: primero un paso exacto (cada palabra contenida en algún
        campo, ignorando mayúsculas y acentos por la collation); si no hay
        resultados y la consulta tiene 3 o más caracteres, un paso aproximado
        por similitud de trigramas. Ambos ordenan por relevancia.

        Args:
            query: Texto parcial.

        Returns:
            Hasta 50 variantes ordenadas por relevancia.
        """
        query = query.strip()
        tokens = tokenize(query)
        if not tokens:
            return []
        results = self._search_exact(query, tokens)
        if results or len(query) < _FUZZY_MIN_QUERY:
            return results
        return self._search_fuzzy(query)

    def search_by_barcode(self, query: str) -> list[VariantView]:
        """Busca por coincidencia parcial de código de barras.

        Args:
            query: Dígitos parciales.

        Returns:
            Hasta 50 variantes.
        """
        return self._fetch(
            self._base_query()
            .where(ProductVariant.barcode.contains(query.strip()))
            .order_by(ProductVariant.barcode)
            .limit(_SEARCH_LIMIT)
        )

    def list_low_stock(self) -> list[VariantView]:
        """Lista variantes activas con ``stock <= min_stock``.

        Returns:
            Variantes en nivel crítico ordenadas por nombre.
        """
        return self._fetch(
            self._base_query()
            .where(ProductVariant.stock <= ProductVariant.min_stock)
            .order_by(Product.name, ProductVariant.label)
        )


# Verificación estática de los protocolos.
_p: ProductRepository = MariadbProductRepository.__new__(MariadbProductRepository)
_v: VariantRepository = MariadbVariantRepository.__new__(MariadbVariantRepository)
