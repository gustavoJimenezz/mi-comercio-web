"""Router del punto de venta (POS).

Endpoints:
    GET  /api/products/barcode/{barcode} — variante por código de barras
    GET  /api/products/search            — variantes por código, nombre o categoría (aproximada)
    GET  /api/products/search-barcode    — variantes por código parcial
    GET  /api/payment-methods            — medios de pago activos
    POST /api/sales                      — procesa una venta (pagos mixtos)
    GET  /api/sales                      — ventas del día con detalle
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend_trade_manager.application.use_cases.errors import NoOpenCashCloseError, NotFoundError
from backend_trade_manager.application.use_cases.get_product_by_code import GetProductByCode
from backend_trade_manager.application.use_cases.process_sale import PaymentLine, ProcessSale, SaleLine
from backend_trade_manager.domain.ports.payment_method_repository import PaymentMethodRepository
from backend_trade_manager.domain.ports.product_repository import VariantRepository
from backend_trade_manager.domain.ports.user_repository import UserRepository
from backend_trade_manager.infrastructure.persistence.mariadb_cash_repository import MariadbCashRepository
from backend_trade_manager.infrastructure.persistence.mariadb_sale_repository import MariadbSaleRepository
from backend_trade_manager.infrastructure.web.dependencies import (
    get_cash_repo,
    get_payment_method_repo,
    get_sale_repo,
    get_session,
    get_user_repo,
    get_variant_repo,
    require_auth,
)
from backend_trade_manager.infrastructure.web.schemas import (
    VariantResponse,
    parse_decimal,
    variant_view_to_response,
)

router = APIRouter(prefix="/api", tags=["pos"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class SaleItemRequest(BaseModel):
    variant_id: int
    quantity: str = Field(..., description="Cantidad como string decimal (ej: '2' o '0.350').")


class SalePaymentRequest(BaseModel):
    payment_method_id: int
    amount: str = Field(..., description="Monto como string decimal.")


class SaleRequest(BaseModel):
    items: list[SaleItemRequest]
    payments: list[SalePaymentRequest]
    # El precio y la caja los determina el servidor, nunca el cliente.


class SaleItemResponse(BaseModel):
    variant_id: int
    quantity: str
    price_at_sale: str
    subtotal: str


class SalePaymentResponse(BaseModel):
    payment_method_id: int
    amount: str


class SaleResponse(BaseModel):
    id: str
    timestamp: str
    total_amount: str
    items: list[SaleItemResponse]
    payments: list[SalePaymentResponse]


class PaymentMethodResponse(BaseModel):
    id: int
    code: str
    name: str
    is_active: bool


# ---------------------------------------------------------------------------
# Catálogo (consulta)
# ---------------------------------------------------------------------------

@router.get("/products/barcode/{barcode}", response_model=VariantResponse)
def get_by_barcode(
    barcode: str,
    variant_repo: VariantRepository = Depends(get_variant_repo),
    _auth: dict = Depends(require_auth),
):
    """Busca una variante activa por código de barras.

    Raises:
        HTTPException 404: Si no existe.
    """
    try:
        view = GetProductByCode(variant_repo).execute(barcode)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if view is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Producto con código '{barcode}' no encontrado.",
        )
    return variant_view_to_response(view)


@router.get("/products/search", response_model=list[VariantResponse])
def search_products(
    q: str = Query(
        ..., min_length=1, description="Código, nombre, presentación o categoría"
    ),
    variant_repo: VariantRepository = Depends(get_variant_repo),
    _auth: dict = Depends(require_auth),
):
    """Busca variantes por código, nombre, presentación o categoría (hasta 50).

    Tolera mayúsculas, acentos, palabras en cualquier orden, prefijos y
    errores de tipeo; ordena por relevancia.
    """
    return [variant_view_to_response(v) for v in variant_repo.search_by_name(q)]


@router.get("/products/search-barcode", response_model=list[VariantResponse])
def search_products_by_barcode(
    q: str = Query(..., min_length=1, description="Dígitos parciales del código"),
    variant_repo: VariantRepository = Depends(get_variant_repo),
    _auth: dict = Depends(require_auth),
):
    """Busca variantes por coincidencia parcial de código de barras (hasta 50)."""
    return [variant_view_to_response(v) for v in variant_repo.search_by_barcode(q)]


@router.get("/payment-methods", response_model=list[PaymentMethodResponse])
def list_payment_methods(
    include_inactive: bool = Query(False),
    pm_repo: PaymentMethodRepository = Depends(get_payment_method_repo),
    _auth: dict = Depends(require_auth),
):
    """Lista los medios de pago (por defecto solo activos)."""
    return [
        PaymentMethodResponse(id=m.id, code=m.code, name=m.name, is_active=m.is_active)
        for m in pm_repo.list_all(include_inactive=include_inactive)
    ]


# ---------------------------------------------------------------------------
# Ventas
# ---------------------------------------------------------------------------

@router.post("/sales", response_model=SaleResponse, status_code=status.HTTP_201_CREATED)
def process_sale(
    body: SaleRequest,
    session: Session = Depends(get_session),
    variant_repo: VariantRepository = Depends(get_variant_repo),
    pm_repo: PaymentMethodRepository = Depends(get_payment_method_repo),
    sale_repo: MariadbSaleRepository = Depends(get_sale_repo),
    cash_repo: MariadbCashRepository = Depends(get_cash_repo),
    auth: dict = Depends(require_auth),
):
    """Procesa y persiste una venta de forma atómica.

    El precio (``price_at_sale``) y el costo (``cost_at_sale``) los fija el
    servidor. La suma de ``payments`` debe igualar el total exacto.

    Raises:
        HTTPException 404: Variante o medio de pago inexistente.
        HTTPException 409: No hay caja abierta.
        HTTPException 422: Cantidades/pagos inválidos, stock insuficiente o
            suma de pagos distinta del total.
    """
    lines = [
        SaleLine(variant_id=i.variant_id, quantity=parse_decimal(i.quantity, "quantity"))
        for i in body.items
    ]
    payments = [
        PaymentLine(
            payment_method_id=p.payment_method_id,
            amount=parse_decimal(p.amount, "amount"),
        )
        for p in body.payments
    ]
    try:
        sale = ProcessSale(sale_repo, variant_repo, pm_repo, cash_repo).execute(
            lines, payments, user_id=auth["user_id"]
        )
    except NoOpenCashCloseError as exc:
        session.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except NotFoundError as exc:
        session.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc

    return SaleResponse(
        id=str(sale.id),
        timestamp=sale.timestamp.isoformat(),
        total_amount=str(sale.total_amount.amount),
        items=[
            SaleItemResponse(
                variant_id=it.variant_id,
                quantity=str(it.quantity),
                price_at_sale=str(it.price_at_sale),
                subtotal=str(it.subtotal.amount),
            )
            for it in sale.items
        ],
        payments=[
            SalePaymentResponse(payment_method_id=p.payment_method_id, amount=str(p.amount))
            for p in sale.payments
        ],
    )


@router.get("/sales")
def list_sales(
    date: str = Query(..., description="Fecha en formato YYYY-MM-DD"),
    sale_repo: MariadbSaleRepository = Depends(get_sale_repo),
    pm_repo: PaymentMethodRepository = Depends(get_payment_method_repo),
    user_repo: UserRepository = Depends(get_user_repo),
    _auth: dict = Depends(require_auth),
):
    """Lista las ventas de un día con ítems, pagos y quién vendió o anuló."""
    try:
        start = datetime.fromisoformat(date + "T00:00:00")
        end = datetime.fromisoformat(date + "T23:59:59.999999")
    except ValueError as exc:
        raise HTTPException(
            status_code=400, detail="Formato de fecha inválido. Use YYYY-MM-DD."
        ) from exc

    methods: dict[int, Optional[str]] = {
        m.id: m.name for m in pm_repo.list_all(include_inactive=True)
    }
    sales = sale_repo.list_by_date_range(start, end)
    users = user_repo.get_names(
        uid
        for sale in sales
        for uid in (sale.user_id, sale.cancelled_by_user_id, sale.cancel_authorized_by_user_id)
    )
    result = []
    for sale in sales:
        result.append(
            {
                "id": str(sale.id),
                "cash_close_id": sale.cash_close_id,
                "timestamp": sale.timestamp.isoformat(),
                "total_amount": str(sale.total_amount.amount),
                "is_cancelled": sale.is_cancelled,
                "cancelled_at": sale.cancelled_at.isoformat() if sale.cancelled_at else None,
                "user_name": users.get(sale.user_id),
                "cancelled_by_name": users.get(sale.cancelled_by_user_id),
                "cancel_authorized_by_name": users.get(sale.cancel_authorized_by_user_id),
                "payments": [
                    {
                        "payment_method_id": p.payment_method_id,
                        "payment_method_name": methods.get(p.payment_method_id),
                        "amount": str(p.amount),
                    }
                    for p in sale.payments
                ],
                "items": [
                    {
                        "variant_id": row["variant_id"],
                        "product_name": row["product_name"],
                        "label": row["label"],
                        "unit": row["unit"],
                        "quantity": str(row["quantity"]),
                        "price_at_sale": str(row["price_at_sale"]),
                        "subtotal": str(row["subtotal"]),
                    }
                    for row in sale_repo.get_sale_items_detail(sale.id)
                ],
            }
        )
    return result
