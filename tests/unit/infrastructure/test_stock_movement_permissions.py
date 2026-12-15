"""Permisos de ``POST /api/variants/{id}/stock-movements``: un operador puede reponer
pero no ajustar el stock."""

import pytest
from fastapi import HTTPException

from backend_trade_manager.infrastructure.web.routers.admin import (
    StockMovementRequest,
    create_stock_movement,
)

_OPERATOR = {"user_id": 2, "user_name": "Ana", "user_role": "operator"}


def test_operator_cannot_adjust_stock() -> None:
    """Un ADJUSTMENT de un operador se rechaza con 403 antes de tocar la base."""
    body = StockMovementRequest(movement_type="ADJUSTMENT", target_stock="10")

    with pytest.raises(HTTPException) as exc:
        create_stock_movement(
            variant_id=1,
            body=body,
            session=None,  # type: ignore[arg-type]
            variant_repo=None,  # type: ignore[arg-type]
            movement_repo=None,  # type: ignore[arg-type]
            auth=_OPERATOR,
        )

    assert exc.value.status_code == 403
