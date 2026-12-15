"""Router del panel de administración.

Endpoints:
    GET    /api/products                              — productos con variantes
    GET    /api/products/low-stock                    — variantes en stock crítico
    GET    /api/products/{id}                         — producto con variantes
    POST   /api/products                              — alta (con variantes y stock inicial)
    PUT    /api/products/{id}                         — editar ficha
    DELETE /api/products/{id}                         — baja lógica (producto + variantes)
    POST   /api/products/{id}/variants                — agregar variante
    PUT    /api/variants/{id}                         — editar variante (sin stock)
    DELETE /api/variants/{id}                         — baja lógica de variante
    GET    /api/variants/{id}/stock-movements         — historial de stock
    POST   /api/variants/{id}/stock-movements         — reposición (auth) / ajuste (admin)
    GET    /api/categories                            — categorías activas
    POST   /api/categories | PUT/DELETE /{id}         — ABM de categorías (baja lógica)
    POST   /api/payment-methods | PUT /{id}           — ABM de medios de pago
    POST   /api/sales/{id}/cancel                     — anular venta (operador: con supervisor)
    GET    /api/users                                 — usuarios (activos o todos)
    POST   /api/users | PUT/DELETE /{id}              — ABM de usuarios (baja lógica)
    POST   /api/users/{id}/avatar | DELETE            — subir / quitar avatar
    GET    /api/devices | DELETE /{id}                — equipos autorizados y revocación
"""

from __future__ import annotations

from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend_trade_manager.application.use_cases.adjust_stock import AdjustStock
from backend_trade_manager.application.use_cases.authorize_device import (
    ListAuthorizedDevices,
    RevokeDevice,
    hash_token,
)
from backend_trade_manager.application.use_cases.cancel_sale import CancelSale
from backend_trade_manager.application.use_cases.errors import ConflictError, NotFoundError
from backend_trade_manager.application.use_cases.manage_user_avatar import (
    MAX_AVATAR_BYTES,
    RemoveUserAvatar,
    SetUserAvatar,
)
from backend_trade_manager.application.use_cases.manage_users import (
    MAX_IDLE_TIMEOUT_MINUTES,
    MIN_IDLE_TIMEOUT_MINUTES,
    CreateUser,
    DeactivateUser,
    UpdateUser,
)
from backend_trade_manager.application.use_cases.manage_catalog import (
    AddVariant,
    CreateProduct,
    VariantInput,
    margin_from_price,
)
from backend_trade_manager.domain.models.category import Category
from backend_trade_manager.domain.models.payment_method import PaymentMethod
from backend_trade_manager.domain.models.product import DEFAULT_VARIANT_LABEL, Product
from backend_trade_manager.domain.models.user import DEFAULT_IDLE_TIMEOUT_MINUTES, User, UserRole
from backend_trade_manager.domain.models.unit import DEFAULT_UNIT, allows_fraction, normalize_unit, to_quantity
from backend_trade_manager.domain.ports.category_repository import CategoryRepository
from backend_trade_manager.domain.ports.payment_method_repository import PaymentMethodRepository
from backend_trade_manager.domain.ports.product_repository import ProductRepository, VariantRepository
from backend_trade_manager.domain.models.stock_movement import StockMovement
from backend_trade_manager.domain.ports.stock_movement_repository import StockMovementRepository
from backend_trade_manager.infrastructure.persistence.mariadb_auth_repository import (
    MariadbDeviceRepository,
    MariadbUserSessionRepository,
)
from backend_trade_manager.infrastructure.persistence.mariadb_cash_repository import MariadbCashRepository
from backend_trade_manager.infrastructure.persistence.mariadb_sale_repository import MariadbSaleRepository
from backend_trade_manager.infrastructure.persistence.mariadb_store_settings_repository import (
    MariadbStoreSettingsRepository,
)
from backend_trade_manager.infrastructure.persistence.mariadb_user_repository import MariadbUserRepository
from backend_trade_manager.infrastructure.storage.local_avatar_storage import LocalAvatarStorage
from backend_trade_manager.infrastructure.web.dependencies import (
    get_avatar_storage,
    get_cash_repo,
    get_category_repo,
    get_device_repo,
    get_payment_method_repo,
    get_product_repo,
    get_sale_repo,
    get_session,
    get_stock_movement_repo,
    get_store_settings_repo,
    get_user_repo,
    get_user_session_repo,
    get_variant_repo,
    require_admin,
    require_auth,
    resolve_supervisor,
)
from backend_trade_manager.infrastructure.web.security import DEVICE_COOKIE
from backend_trade_manager.infrastructure.web.schemas import (
    SupervisorCredentials,
    VariantAdminResponse,
    VariantResponse,
    parse_decimal,
    user_avatar_url,
    variant_to_admin_response,
    variant_view_to_response,
)

router = APIRouter(prefix="/api", tags=["admin"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class ProductResponse(BaseModel):
    id: int
    name: str
    category_id: Optional[int]
    is_active: bool
    variants: list[VariantAdminResponse]


class VariantCreateRequest(BaseModel):
    current_cost: str
    margin_percent: str = "30"
    final_price: Optional[str] = Field(None, description="Si se envía, tiene prioridad sobre el margen.")
    label: str = DEFAULT_VARIANT_LABEL
    barcode: Optional[str] = None
    unit: str = DEFAULT_UNIT
    min_stock: str = "0"
    initial_stock: str = Field("0", description="Se registra como movimiento RESTOCK.")


class ProductCreateRequest(BaseModel):
    name: str
    category_id: Optional[int] = None
    variants: list[VariantCreateRequest] = Field(..., min_length=1)


class ProductUpdateRequest(BaseModel):
    name: Optional[str] = None
    category_id: Optional[int] = None
    clear_category: bool = False


class VariantUpdateRequest(BaseModel):
    label: Optional[str] = None
    barcode: Optional[str] = None
    clear_barcode: bool = False
    unit: Optional[str] = None
    current_cost: Optional[str] = None
    margin_percent: Optional[str] = None
    final_price: Optional[str] = None
    min_stock: Optional[str] = None
    is_active: Optional[bool] = None


class StockMovementRequest(BaseModel):
    movement_type: str = Field(..., description="RESTOCK | ADJUSTMENT")
    quantity_delta: Optional[str] = Field(None, description="Variación (+/−).")
    target_stock: Optional[str] = Field(None, description="Stock final (solo ADJUSTMENT).")
    note: Optional[str] = None


class StockMovementResponse(BaseModel):
    id: Optional[int]
    variant_id: int
    movement_type: str
    quantity_delta: str
    note: Optional[str]
    created_at: str
    user_name: Optional[str]


class CategoryResponse(BaseModel):
    id: int
    name: str
    is_active: bool


class CategoryRequest(BaseModel):
    name: str


class PaymentMethodRequest(BaseModel):
    code: str
    name: str
    is_active: bool = True


class PaymentMethodUpdateRequest(BaseModel):
    name: Optional[str] = None
    is_active: Optional[bool] = None


class PaymentMethodResponse(BaseModel):
    id: int
    code: str
    name: str
    is_active: bool


class UserResponse(BaseModel):
    id: int
    name: str
    role: str
    is_active: bool
    idle_timeout_minutes: int
    avatar_url: Optional[str]


class UserCreateRequest(BaseModel):
    name: str = Field(max_length=200)
    role: Literal["admin", "operator"]
    pin: str = Field(max_length=32)
    idle_timeout_minutes: int = Field(
        default=DEFAULT_IDLE_TIMEOUT_MINUTES,
        ge=MIN_IDLE_TIMEOUT_MINUTES,
        le=MAX_IDLE_TIMEOUT_MINUTES,
    )


class UserUpdateRequest(BaseModel):
    # Todos opcionales: los que no se envían no cambian.
    name: Optional[str] = Field(default=None, max_length=200)
    role: Optional[Literal["admin", "operator"]] = None
    pin: Optional[str] = Field(default=None, max_length=32)
    idle_timeout_minutes: Optional[int] = Field(
        default=None, ge=MIN_IDLE_TIMEOUT_MINUTES, le=MAX_IDLE_TIMEOUT_MINUTES
    )
    is_active: Optional[bool] = None


class CancelSaleRequest(BaseModel):
    # Obligatorio si quien anula no es admin.
    supervisor: Optional[SupervisorCredentials] = None


class DeviceResponse(BaseModel):
    id: int
    google_email: str
    label: str
    created_at: str
    last_seen_at: str
    expires_at: str
    is_current: bool


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _product_to_response(p: Product) -> ProductResponse:
    """Serializa un producto con sus variantes."""
    return ProductResponse(
        id=p.id,
        name=p.name,
        category_id=p.category_id,
        is_active=p.is_active,
        variants=[variant_to_admin_response(v) for v in p.variants],
    )


def _variant_input(body: VariantCreateRequest) -> VariantInput:
    """Convierte el request de alta de variante en ``VariantInput``."""
    return VariantInput(
        current_cost=parse_decimal(body.current_cost, "current_cost"),
        margin_percent=parse_decimal(body.margin_percent, "margin_percent"),
        final_price=parse_decimal(body.final_price, "final_price"),
        label=body.label,
        barcode=body.barcode,
        unit=body.unit,
        min_stock=parse_decimal(body.min_stock, "min_stock"),
        initial_stock=parse_decimal(body.initial_stock, "initial_stock"),
    )


def _bad_request(session: Session, exc: Exception) -> HTTPException:
    """Hace rollback y construye la respuesta HTTP según el tipo de error."""
    session.rollback()
    if isinstance(exc, NotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, ConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


def _get_product_or_404(repo: ProductRepository, product_id: int) -> Product:
    """Obtiene el producto o responde 404."""
    product = repo.get_by_id(product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Producto id={product_id} no encontrado.",
        )
    return product


# ---------------------------------------------------------------------------
# Productos
# ---------------------------------------------------------------------------

@router.get("/products", response_model=list[ProductResponse])
def list_products(
    include_inactive: bool = Query(False),
    product_repo: ProductRepository = Depends(get_product_repo),
    _auth: dict = Depends(require_auth),
):
    """Lista los productos con sus variantes, ordenados por nombre."""
    return [
        _product_to_response(p)
        for p in product_repo.list_all(include_inactive=include_inactive)
    ]


@router.get("/products/low-stock", response_model=list[VariantResponse])
def list_low_stock(
    variant_repo: VariantRepository = Depends(get_variant_repo),
    _auth: dict = Depends(require_auth),
):
    """Lista las variantes activas con stock en nivel crítico."""
    return [variant_view_to_response(v) for v in variant_repo.list_low_stock()]


@router.get("/products/{product_id}", response_model=ProductResponse)
def get_product(
    product_id: int,
    product_repo: ProductRepository = Depends(get_product_repo),
    _auth: dict = Depends(require_auth),
):
    """Retorna un producto con todas sus variantes."""
    return _product_to_response(_get_product_or_404(product_repo, product_id))


@router.post("/products", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    body: ProductCreateRequest,
    session: Session = Depends(get_session),
    product_repo: ProductRepository = Depends(get_product_repo),
    movement_repo: StockMovementRepository = Depends(get_stock_movement_repo),
    auth: dict = Depends(require_admin),
):
    """Crea un producto con sus variantes; el stock inicial se registra como RESTOCK."""
    specs = [_variant_input(v) for v in body.variants]
    try:
        product = CreateProduct(product_repo, movement_repo).execute(
            name=body.name,
            variants=specs,
            category_id=body.category_id,
            user_id=auth["user_id"],
        )
        session.commit()
    except (ValueError, NotFoundError) as exc:
        raise _bad_request(session, exc) from exc
    return _product_to_response(product)


@router.put("/products/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: int,
    body: ProductUpdateRequest,
    session: Session = Depends(get_session),
    product_repo: ProductRepository = Depends(get_product_repo),
    _auth: dict = Depends(require_admin),
):
    """Edita la ficha del producto (nombre y categoría)."""
    product = _get_product_or_404(product_repo, product_id)
    try:
        if body.name is not None:
            name = body.name.strip()
            if not name:
                raise ValueError("El nombre del producto no puede estar vacío.")
            product.name = name
        if body.clear_category:
            product.category_id = None
        elif body.category_id is not None:
            product.category_id = body.category_id
        product_repo.save(product)
        session.commit()
    except ValueError as exc:
        raise _bad_request(session, exc) from exc
    return _product_to_response(product)


@router.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(
    product_id: int,
    session: Session = Depends(get_session),
    product_repo: ProductRepository = Depends(get_product_repo),
    _auth: dict = Depends(require_admin),
):
    """Baja lógica del producto y sus variantes (se conserva el historial)."""
    product = _get_product_or_404(product_repo, product_id)
    product.deactivate()
    try:
        product_repo.save(product)
        session.commit()
    except ValueError as exc:
        raise _bad_request(session, exc) from exc


# ---------------------------------------------------------------------------
# Variantes
# ---------------------------------------------------------------------------

@router.post(
    "/products/{product_id}/variants",
    response_model=VariantAdminResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_variant(
    product_id: int,
    body: VariantCreateRequest,
    session: Session = Depends(get_session),
    product_repo: ProductRepository = Depends(get_product_repo),
    movement_repo: StockMovementRepository = Depends(get_stock_movement_repo),
    auth: dict = Depends(require_admin),
):
    """Agrega una variante a un producto existente."""
    spec = _variant_input(body)
    try:
        variant = AddVariant(product_repo, movement_repo).execute(
            product_id, spec, user_id=auth["user_id"]
        )
        session.commit()
    except (ValueError, NotFoundError) as exc:
        raise _bad_request(session, exc) from exc
    return variant_to_admin_response(variant)


@router.put("/variants/{variant_id}", response_model=VariantAdminResponse)
def update_variant(
    variant_id: int,
    body: VariantUpdateRequest,
    session: Session = Depends(get_session),
    product_repo: ProductRepository = Depends(get_product_repo),
    variant_repo: VariantRepository = Depends(get_variant_repo),
    auth: dict = Depends(require_admin),
):
    """Edita una variante. El stock no se edita aquí: usar stock-movements."""
    view = variant_repo.get_by_id(variant_id)
    if view is None:
        raise HTTPException(status_code=404, detail=f"Variante id={variant_id} no encontrada.")
    variant = view.variant
    try:
        if body.label is not None:
            label = body.label.strip() or DEFAULT_VARIANT_LABEL
            if len(label) > 150:
                raise ValueError("La descripción de la variante no puede superar 150 caracteres.")
            variant.label = label
        if body.clear_barcode:
            variant.barcode = None
        elif body.barcode is not None:
            barcode = body.barcode.strip() or None
            if barcode is not None and len(barcode) > 50:
                raise ValueError("El código de barras no puede superar 50 caracteres.")
            variant.barcode = barcode
        if body.unit is not None:
            new_unit = normalize_unit(body.unit)
            if not allows_fraction(new_unit) and any(
                q != q.to_integral_value() for q in (variant.stock, variant.min_stock)
            ):
                raise ValueError(
                    f"No se puede pasar a '{new_unit}': el stock actual es fraccionario."
                )
            variant.unit = new_unit
        if body.current_cost is not None:
            variant.update_cost(parse_decimal(body.current_cost, "current_cost"))
        if body.final_price is not None:
            variant.update_margin(
                margin_from_price(
                    variant.current_cost, parse_decimal(body.final_price, "final_price")
                )
            )
        elif body.margin_percent is not None:
            variant.update_margin(parse_decimal(body.margin_percent, "margin_percent"))
        if body.min_stock is not None:
            min_stock = to_quantity(parse_decimal(body.min_stock, "min_stock"))
            if min_stock < 0:
                raise ValueError("El stock mínimo no puede ser negativo.")
            variant.min_stock = min_stock
        if body.is_active is not None:
            variant.is_active = body.is_active
        product_repo.save_variant(variant, auth["user_id"])
        session.commit()
    except ValueError as exc:
        raise _bad_request(session, exc) from exc
    return variant_to_admin_response(variant)


@router.delete("/variants/{variant_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_variant(
    variant_id: int,
    session: Session = Depends(get_session),
    product_repo: ProductRepository = Depends(get_product_repo),
    variant_repo: VariantRepository = Depends(get_variant_repo),
    _auth: dict = Depends(require_admin),
):
    """Baja lógica de una variante (si es la última activa, baja también el producto)."""
    view = variant_repo.get_by_id(variant_id)
    if view is None:
        raise HTTPException(status_code=404, detail=f"Variante id={variant_id} no encontrada.")
    product = _get_product_or_404(product_repo, view.variant.product_id)
    for variant in product.variants:
        if variant.id == variant_id:
            variant.is_active = False
    if not product.active_variants:
        product.is_active = False
    try:
        product_repo.save(product)
        session.commit()
    except ValueError as exc:
        raise _bad_request(session, exc) from exc


@router.get("/variants/{variant_id}/stock-movements", response_model=list[StockMovementResponse])
def list_stock_movements(
    variant_id: int,
    limit: int = Query(200, ge=1, le=1000),
    movement_repo: StockMovementRepository = Depends(get_stock_movement_repo),
    user_repo: MariadbUserRepository = Depends(get_user_repo),
    _auth: dict = Depends(require_auth),
):
    """Historial de movimientos de stock de una variante (más recientes primero)."""
    movements = movement_repo.list_by_variant(variant_id, limit=limit)
    users = user_repo.get_names(m.user_id for m in movements)
    return [_stock_movement_response(m, users) for m in movements]


@router.post(
    "/variants/{variant_id}/stock-movements",
    response_model=StockMovementResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_stock_movement(
    variant_id: int,
    body: StockMovementRequest,
    session: Session = Depends(get_session),
    variant_repo: VariantRepository = Depends(get_variant_repo),
    movement_repo: StockMovementRepository = Depends(get_stock_movement_repo),
    auth: dict = Depends(require_auth),
):
    """Registra una reposición (RESTOCK) o un ajuste (ADJUSTMENT) de stock.

    Cualquier usuario autenticado puede reponer; los ajustes exigen rol admin.

    Raises:
        HTTPException 403: Si un usuario sin rol admin intenta un ``ADJUSTMENT``.
    """
    if body.movement_type == "ADJUSTMENT" and auth["user_role"] != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo un administrador puede ajustar el stock.",
        )
    try:
        movement = AdjustStock(variant_repo, movement_repo).execute(
            variant_id=variant_id,
            movement_type=body.movement_type,
            quantity_delta=parse_decimal(body.quantity_delta, "quantity_delta"),
            target_stock=parse_decimal(body.target_stock, "target_stock"),
            note=body.note,
            user_id=auth["user_id"],
        )
        session.commit()
    except (ValueError, NotFoundError) as exc:
        raise _bad_request(session, exc) from exc
    return _stock_movement_response(movement, {auth["user_id"]: auth["user_name"]})


def _stock_movement_response(m: StockMovement, users: dict[int, str]) -> StockMovementResponse:
    """Serializa un movimiento de stock con el nombre de quien lo registró.

    Args:
        m: Movimiento persistido.
        users: Nombres de usuario por id.

    Returns:
        StockMovementResponse (``user_name`` es None en movimientos previos a
        la auditoría por usuario).
    """
    return StockMovementResponse(
        id=m.id,
        variant_id=m.variant_id,
        movement_type=m.movement_type.value,
        quantity_delta=str(m.quantity_delta),
        note=m.note,
        created_at=m.created_at.isoformat(),
        user_name=users.get(m.user_id) if m.user_id is not None else None,
    )


# ---------------------------------------------------------------------------
# Categorías
# ---------------------------------------------------------------------------

@router.get("/categories", response_model=list[CategoryResponse])
def list_categories(
    include_inactive: bool = Query(False),
    category_repo: CategoryRepository = Depends(get_category_repo),
    _auth: dict = Depends(require_auth),
):
    """Lista las categorías (por defecto solo activas)."""
    return [
        CategoryResponse(id=c.id, name=c.name, is_active=c.is_active)
        for c in category_repo.list_all(include_inactive=include_inactive)
    ]


@router.post("/categories", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(
    body: CategoryRequest,
    session: Session = Depends(get_session),
    category_repo: CategoryRepository = Depends(get_category_repo),
    _auth: dict = Depends(require_admin),
):
    """Crea una categoría, o reactiva la dada de baja que tenga el mismo nombre.

    Raises:
        HTTPException: 400 si el nombre está vacío, es demasiado largo o ya
            pertenece a una categoría activa.
    """
    name = body.name.strip()
    try:
        existing = category_repo.get_by_name(name) if name else None
        if existing is not None and existing.is_active:
            raise ValueError(f"Ya existe una categoría con el nombre '{existing.name}'.")
        if existing is not None:
            category = Category(name=name, is_active=True, id=existing.id)
        else:
            category = Category(name=name)
        saved = category_repo.save(category)
        session.commit()
    except ValueError as exc:
        raise _bad_request(session, exc) from exc
    return CategoryResponse(id=saved.id, name=saved.name, is_active=saved.is_active)


@router.put("/categories/{category_id}", response_model=CategoryResponse)
def update_category(
    category_id: int,
    body: CategoryRequest,
    session: Session = Depends(get_session),
    category_repo: CategoryRepository = Depends(get_category_repo),
    _auth: dict = Depends(require_admin),
):
    """Renombra una categoría."""
    try:
        saved = category_repo.save(Category(name=body.name.strip(), id=category_id))
        session.commit()
    except ValueError as exc:
        raise _bad_request(session, exc) from exc
    return CategoryResponse(id=saved.id, name=saved.name, is_active=saved.is_active)


@router.delete("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(
    category_id: int,
    session: Session = Depends(get_session),
    category_repo: CategoryRepository = Depends(get_category_repo),
    _auth: dict = Depends(require_admin),
):
    """Baja lógica de una categoría."""
    category_repo.delete(category_id)
    session.commit()


# ---------------------------------------------------------------------------
# Medios de pago
# ---------------------------------------------------------------------------

def _pm_response(m: PaymentMethod) -> PaymentMethodResponse:
    """Serializa un medio de pago."""
    return PaymentMethodResponse(id=m.id, code=m.code, name=m.name, is_active=m.is_active)


@router.post(
    "/payment-methods",
    response_model=PaymentMethodResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_payment_method(
    body: PaymentMethodRequest,
    session: Session = Depends(get_session),
    pm_repo: PaymentMethodRepository = Depends(get_payment_method_repo),
    _auth: dict = Depends(require_admin),
):
    """Crea un medio de pago (el código ``CASH`` está reservado al efectivo)."""
    try:
        method = pm_repo.save(
            PaymentMethod(code=body.code, name=body.name, is_active=body.is_active)
        )
        session.commit()
    except ValueError as exc:
        raise _bad_request(session, exc) from exc
    return _pm_response(method)


@router.put("/payment-methods/{payment_method_id}", response_model=PaymentMethodResponse)
def update_payment_method(
    payment_method_id: int,
    body: PaymentMethodUpdateRequest,
    session: Session = Depends(get_session),
    pm_repo: PaymentMethodRepository = Depends(get_payment_method_repo),
    _auth: dict = Depends(require_admin),
):
    """Renombra o habilita/deshabilita un medio de pago (el código no cambia)."""
    method = pm_repo.get_by_id(payment_method_id)
    if method is None:
        raise HTTPException(status_code=404, detail="Medio de pago no encontrado.")
    try:
        if body.name is not None:
            name = body.name.strip()
            if not name or len(name) > 80:
                raise ValueError("El nombre debe tener entre 1 y 80 caracteres.")
            method.name = name
        if body.is_active is not None:
            method.is_active = body.is_active
        pm_repo.save(method)
        session.commit()
    except ValueError as exc:
        raise _bad_request(session, exc) from exc
    return _pm_response(method)


# ---------------------------------------------------------------------------
# Ventas — anulación
# ---------------------------------------------------------------------------

@router.post("/sales/{sale_id}/cancel", status_code=status.HTTP_204_NO_CONTENT)
def cancel_sale(
    sale_id: str,
    body: CancelSaleRequest,
    sale_repo: MariadbSaleRepository = Depends(get_sale_repo),
    cash_repo: MariadbCashRepository = Depends(get_cash_repo),
    user_repo: MariadbUserRepository = Depends(get_user_repo),
    auth: dict = Depends(require_auth),
):
    """Anula una venta de la caja abierta y repone el stock (movimientos SALE_CANCEL).

    Un admin anula directamente; un operador necesita la autorización de un
    admin (``supervisor``), que queda registrada en la venta.

    Raises:
        HTTPException 400: UUID inválido.
        HTTPException 401/403/429: Falta la autorización, el PIN del supervisor
            es incorrecto, no es admin o está bloqueado por intentos.
        HTTPException 404: La venta no existe.
        HTTPException 409: La venta ya estaba anulada o pertenece a una caja cerrada.
    """
    try:
        uuid = UUID(sale_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Identificador de venta inválido.") from exc
    try:
        authorized_by = resolve_supervisor(auth, body.supervisor, user_repo)
        CancelSale(sale_repo, cash_repo).execute(
            uuid, user_id=auth["user_id"], authorized_by_user_id=authorized_by
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Usuarios
# ---------------------------------------------------------------------------

def _user_response(u: User) -> UserResponse:
    """Serializa un usuario (nunca incluye el hash del PIN)."""
    return UserResponse(
        id=u.id,
        name=u.name,
        role=u.role.value,
        is_active=u.is_active,
        idle_timeout_minutes=u.idle_timeout_minutes,
        avatar_url=user_avatar_url(u),
    )


@router.get("/users", response_model=list[UserResponse])
def list_users(
    include_inactive: bool = Query(default=False),
    user_repo: MariadbUserRepository = Depends(get_user_repo),
    _auth: dict = Depends(require_admin),
):
    """Lista los usuarios ordenados por nombre; por defecto solo activos (solo ADMIN)."""
    return [_user_response(u) for u in user_repo.list_all(include_inactive=include_inactive)]


@router.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    body: UserCreateRequest,
    session: Session = Depends(get_session),
    user_repo: MariadbUserRepository = Depends(get_user_repo),
    _auth: dict = Depends(require_admin),
):
    """Da de alta un usuario (solo ADMIN).

    Raises:
        HTTPException 400: Nombre vacío o repetido, PIN que no es de 4 dígitos.
    """
    try:
        user = CreateUser(user_repo).execute(
            body.name, UserRole(body.role), body.pin, body.idle_timeout_minutes
        )
    except ValueError as exc:
        raise _bad_request(session, exc) from exc
    return _user_response(user)


@router.put("/users/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    body: UserUpdateRequest,
    session: Session = Depends(get_session),
    user_repo: MariadbUserRepository = Depends(get_user_repo),
    auth: dict = Depends(require_admin),
):
    """Edita nombre, rol, PIN, bloqueo de pantalla o estado de un usuario (solo ADMIN).

    Raises:
        HTTPException 400: Datos inválidos o nombre repetido.
        HTTPException 404: El usuario no existe.
        HTTPException 409: Dejaría sin admin al propio usuario o al último admin activo.
    """
    try:
        user = UpdateUser(user_repo).execute(
            user_id,
            auth["user_id"],
            name=body.name,
            role=UserRole(body.role) if body.role is not None else None,
            pin=body.pin,
            idle_timeout_minutes=body.idle_timeout_minutes,
            is_active=body.is_active,
        )
    except (ValueError, NotFoundError) as exc:
        raise _bad_request(session, exc) from exc
    return _user_response(user)


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: int,
    session: Session = Depends(get_session),
    user_repo: MariadbUserRepository = Depends(get_user_repo),
    auth: dict = Depends(require_admin),
):
    """Baja lógica de un usuario (solo ADMIN): sus sesiones dejan de valer.

    Raises:
        HTTPException 404: El usuario no existe.
        HTTPException 409: Es el propio usuario o el último admin activo.
    """
    try:
        DeactivateUser(user_repo).execute(user_id, auth["user_id"])
    except (ValueError, NotFoundError) as exc:
        raise _bad_request(session, exc) from exc


@router.post("/users/{user_id}/avatar", response_model=UserResponse)
def upload_user_avatar(
    user_id: int,
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
    user_repo: MariadbUserRepository = Depends(get_user_repo),
    storage: LocalAvatarStorage = Depends(get_avatar_storage),
    _auth: dict = Depends(require_admin),
):
    """Sube o reemplaza el avatar de un usuario (solo ADMIN).

    Raises:
        HTTPException 400: Archivo vacío, de más de 1 MB o que no es JPG/PNG/WEBP.
        HTTPException 404: El usuario no existe.
    """
    # Se lee un byte de más para detectar el exceso sin cargar archivos enormes.
    content = file.file.read(MAX_AVATAR_BYTES + 1)
    try:
        user = SetUserAvatar(user_repo, storage).execute(user_id, content)
    except (ValueError, NotFoundError) as exc:
        raise _bad_request(session, exc) from exc
    return _user_response(user)


@router.delete("/users/{user_id}/avatar", response_model=UserResponse)
def delete_user_avatar(
    user_id: int,
    session: Session = Depends(get_session),
    user_repo: MariadbUserRepository = Depends(get_user_repo),
    storage: LocalAvatarStorage = Depends(get_avatar_storage),
    _auth: dict = Depends(require_admin),
):
    """Quita el avatar de un usuario (solo ADMIN). Si no tenía, no hace nada.

    Raises:
        HTTPException 404: El usuario no existe.
    """
    try:
        user = RemoveUserAvatar(user_repo, storage).execute(user_id)
    except NotFoundError as exc:
        raise _bad_request(session, exc) from exc
    return _user_response(user)


# ---------------------------------------------------------------------------
# Equipos autorizados
# ---------------------------------------------------------------------------

@router.get("/devices", response_model=list[DeviceResponse])
def list_devices(
    request: Request,
    device_repo: MariadbDeviceRepository = Depends(get_device_repo),
    settings_repo: MariadbStoreSettingsRepository = Depends(get_store_settings_repo),
    _auth: dict = Depends(require_admin),
):
    """Lista los equipos autorizados vigentes (sin revocar ni vencer), solo ADMIN."""
    current_token_hash = hash_token(request.cookies.get(DEVICE_COOKIE, ""))
    return [
        DeviceResponse(
            id=d.id,
            google_email=d.google_email,
            label=d.label,
            created_at=d.created_at.isoformat(),
            last_seen_at=d.last_seen_at.isoformat(),
            expires_at=expires_at.isoformat(),
            is_current=d.token_hash == current_token_hash,
        )
        for d, expires_at in ListAuthorizedDevices(device_repo, settings_repo).execute()
    ]


@router.delete("/devices/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_device(
    device_id: int,
    device_repo: MariadbDeviceRepository = Depends(get_device_repo),
    session_repo: MariadbUserSessionRepository = Depends(get_user_session_repo),
    _auth: dict = Depends(require_admin),
):
    """Revoca un equipo y cierra sus sesiones (solo ADMIN).

    Raises:
        HTTPException 404: El equipo no existe.
    """
    try:
        RevokeDevice(device_repo, session_repo).execute(device_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
