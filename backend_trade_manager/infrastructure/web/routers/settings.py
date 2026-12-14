"""Router de configuración global del negocio.

Endpoints:
    GET /api/settings  — configuración vigente (cualquier usuario autenticado)
    PUT /api/settings  — cambia ``business_mode`` y/o ``device_auth_days`` (solo ADMIN)
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend_trade_manager.application.use_cases.get_store_settings import GetStoreSettings
from backend_trade_manager.application.use_cases.update_store_settings import UpdateStoreSettings
from backend_trade_manager.domain.models.store_settings import (
    MAX_DEVICE_AUTH_DAYS,
    MIN_DEVICE_AUTH_DAYS,
    BusinessMode,
    StoreSettings,
)
from backend_trade_manager.domain.ports.store_settings_repository import StoreSettingsRepository
from backend_trade_manager.infrastructure.web.dependencies import (
    get_session,
    get_store_settings_repo,
    require_admin,
    require_auth,
)

router = APIRouter(prefix="/api/settings", tags=["settings"])


class StoreSettingsResponse(BaseModel):
    business_mode: str
    available_modes: list[str]
    device_auth_days: int
    device_auth_days_range: list[int]
    updated_at: str


class StoreSettingsUpdateRequest(BaseModel):
    # Actualización parcial: los campos omitidos no cambian.
    business_mode: Optional[str] = None
    device_auth_days: Optional[int] = None


def _to_response(settings: StoreSettings) -> StoreSettingsResponse:
    """Serializa la configuración."""
    return StoreSettingsResponse(
        business_mode=settings.business_mode.value,
        available_modes=[m.value for m in BusinessMode],
        device_auth_days=settings.device_auth_days,
        device_auth_days_range=[MIN_DEVICE_AUTH_DAYS, MAX_DEVICE_AUTH_DAYS],
        updated_at=settings.updated_at.isoformat(),
    )


@router.get("", response_model=StoreSettingsResponse)
def get_settings(
    session: Session = Depends(get_session),
    repo: StoreSettingsRepository = Depends(get_store_settings_repo),
    _auth: dict = Depends(require_auth),
):
    """Retorna la configuración (la UI adapta el POS según ``business_mode``)."""
    settings = GetStoreSettings(repo).execute()
    session.commit()  # por si se creó la fila por defecto
    return _to_response(settings)


@router.put("", response_model=StoreSettingsResponse)
def update_settings(
    body: StoreSettingsUpdateRequest,
    session: Session = Depends(get_session),
    repo: StoreSettingsRepository = Depends(get_store_settings_repo),
    _auth: dict = Depends(require_admin),
):
    """Actualiza la configuración; solo cambian los campos enviados.

    - ``business_mode``: ``SIMPLE`` | ``VARIANTS`` | ``WEIGHTED``.
    - ``device_auth_days``: cada cuántos días los equipos vuelven a ingresar con
      Google. Aplica también a los equipos ya autorizados.

    Raises:
        HTTPException 422: Modo inválido o días fuera de rango.
    """
    mode = body.business_mode.strip().upper() if body.business_mode is not None else None
    if mode is not None and mode not in {m.value for m in BusinessMode}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Modo inválido. Valores: {[m.value for m in BusinessMode]}",
        )
    try:
        settings = UpdateStoreSettings(repo).execute(
            business_mode=mode, device_auth_days=body.device_auth_days
        )
        session.commit()
    except ValueError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    return _to_response(settings)
