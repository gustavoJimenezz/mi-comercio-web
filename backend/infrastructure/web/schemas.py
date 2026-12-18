"""Esquemas Pydantic y helpers compartidos por los routers.

Convención: montos y cantidades viajan como ``str`` (nunca float) y se
convierten a ``Decimal`` en el límite del sistema.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional

from fastapi import HTTPException, status
from pydantic import BaseModel, Field

from domain.models.product import ProductVariant
from domain.models.user import User
from domain.ports.product_repository import VariantView


def user_avatar_url(user: User, base_path: str) -> Optional[str]:
    """URL del avatar de un usuario, o None si no tiene.

    Lleva el nombre del archivo como versión (``?v=``): cambia en cada subida,
    así el navegador puede cachear la imagen sin mostrar una vieja.

    Args:
        user: Usuario con id asignado.
        base_path: Ruta base del despliegue (``AuthConfig.base_path``; spec 001, RF-28).

    Returns:
        ``<ruta base>/api/auth/users/{id}/avatar?v=<archivo>`` o None.
    """
    if not user.avatar_filename:
        return None
    version = user.avatar_filename.split(".", 1)[0]
    return f"{base_path}/api/auth/users/{user.id}/avatar?v={version}"


def parse_decimal(value: Optional[str], field: str) -> Optional[Decimal]:
    """Convierte un string a Decimal o responde 422.

    Args:
        value: Valor recibido (None se preserva).
        field: Nombre del campo para el mensaje de error.

    Returns:
        Decimal o None.

    Raises:
        HTTPException 422: Si el valor no es numérico.
    """
    if value is None:
        return None
    try:
        result = Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"'{field}' inválido: '{value}'.",
        ) from exc
    if not result.is_finite():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"'{field}' inválido: '{value}'.",
        )
    return result


class VariantResponse(BaseModel):
    """Variante vendible tal como la consume el POS."""

    variant_id: int
    product_id: int
    product_name: str
    display_name: str
    label: str
    barcode: Optional[str]
    unit: str
    current_price: str
    stock: str
    is_low_stock: bool
    category_id: Optional[int]
    category_name: Optional[str] = None


class VariantAdminResponse(BaseModel):
    """Variante con datos de costo/margen (panel de administración)."""

    id: int
    product_id: int
    label: str
    barcode: Optional[str]
    unit: str
    current_cost: str
    margin_percent: str
    current_price: str
    stock: str
    min_stock: str
    is_low_stock: bool
    is_active: bool


def variant_view_to_response(view: VariantView) -> VariantResponse:
    """Construye la respuesta del POS a partir de un ``VariantView``.

    Args:
        view: Variante con datos del producto.

    Returns:
        VariantResponse.
    """
    v = view.variant
    return VariantResponse(
        variant_id=v.id,
        product_id=v.product_id,
        product_name=view.product_name,
        display_name=view.display_name,
        label=v.label,
        barcode=v.barcode,
        unit=v.unit,
        current_price=str(v.current_price.amount),
        stock=str(v.stock),
        is_low_stock=v.is_low_stock,
        category_id=view.category_id,
        category_name=view.category_name,
    )


def variant_to_admin_response(v: ProductVariant) -> VariantAdminResponse:
    """Construye la respuesta de administración de una variante.

    Args:
        v: Variante.

    Returns:
        VariantAdminResponse.
    """
    return VariantAdminResponse(
        id=v.id,
        product_id=v.product_id,
        label=v.label,
        barcode=v.barcode,
        unit=v.unit,
        current_cost=str(v.current_cost),
        margin_percent=str(v.margin_percent),
        current_price=str(v.current_price.amount),
        stock=str(v.stock),
        min_stock=str(v.min_stock),
        is_low_stock=v.is_low_stock,
        is_active=v.is_active,
    )


class SupervisorCredentials(BaseModel):
    """Administrador que autoriza una acción sensible de un operador.

    Se envía dentro del body de la operación (anular venta, egreso de caja);
    la sesión no cambia.
    """

    user_id: int
    pin: str = Field(min_length=1, max_length=32)
