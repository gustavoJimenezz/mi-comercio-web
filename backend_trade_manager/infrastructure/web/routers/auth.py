"""Router de autenticación en dos capas.

Capa 1 — equipo (Google):
    GET  /api/auth/device           — ¿este navegador está autorizado? (y hasta cuándo)
    GET  /api/auth/google/login     — redirige al login de Google
    GET  /api/auth/google/callback  — autoriza el equipo y vuelve a la app

Capa 2 — operador (PIN, solo en equipos autorizados):
    GET  /api/auth/users            — usuarios activos para el selector
    GET  /api/auth/users/{id}/avatar — imagen del avatar de un usuario
    POST /api/auth/login            — inicia sesión con user_id + PIN
    POST /api/auth/logout           — cierra la sesión
    GET  /api/auth/me               — sesión activa (401 sin sesión; indica si está bloqueada)
    POST /api/auth/lock             — bloquea la pantalla
    POST /api/auth/unlock           — desbloquea con el PIN del usuario de la sesión
"""

from __future__ import annotations

import logging
from typing import Optional
from urllib.parse import quote

from authlib.integrations.base_client.errors import OAuthError
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field

from backend_trade_manager.application.use_cases.authenticate_user import (
    AuthenticationError,
    VerifyUserPin,
)
from backend_trade_manager.application.use_cases.authorize_device import (
    AccountNotAllowedError,
    AuthorizeDevice,
)
from backend_trade_manager.application.use_cases.manage_user_avatar import AVATAR_MEDIA_TYPES
from backend_trade_manager.application.use_cases.user_session import (
    EndSession,
    LockSession,
    SessionContext,
    StartSession,
    UnlockSession,
)
from backend_trade_manager.domain.models.device import Device
from backend_trade_manager.domain.models.user import User
from backend_trade_manager.infrastructure.persistence.mariadb_auth_repository import (
    MariadbDeviceRepository,
    MariadbUserSessionRepository,
)
from backend_trade_manager.infrastructure.persistence.mariadb_store_settings_repository import (
    MariadbStoreSettingsRepository,
)
from backend_trade_manager.infrastructure.persistence.mariadb_user_repository import (
    MariadbUserRepository,
)
from backend_trade_manager.infrastructure.storage.local_avatar_storage import LocalAvatarStorage
from backend_trade_manager.infrastructure.web.dependencies import (
    get_auth_config,
    get_avatar_storage,
    get_current_device,
    get_device_repo,
    get_session_context,
    get_store_settings_repo,
    get_user_repo,
    get_user_session_repo,
    pin_error_to_http,
    require_device,
)
from backend_trade_manager.infrastructure.web.schemas import user_avatar_url
from backend_trade_manager.infrastructure.web.security import (
    DEVICE_COOKIE,
    SESSION_COOKIE,
    AuthConfig,
    clear_cookie,
    set_device_cookie,
    set_session_cookie,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["auth"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class DeviceStatusResponse(BaseModel):
    authorized: bool
    google_email: Optional[str]
    # Cuándo vence la autorización (hay que volver a ingresar con Google).
    expires_at: Optional[str]


class LoginRequest(BaseModel):
    user_id: int
    pin: str = Field(min_length=1, max_length=32)


class UnlockRequest(BaseModel):
    pin: str = Field(min_length=1, max_length=32)


class UserListItem(BaseModel):
    id: int
    name: str
    role: str
    # Ruta relativa de la imagen, o None si no tiene avatar.
    avatar_url: Optional[str]


class SessionUserResponse(BaseModel):
    user_id: int
    user_name: str
    user_role: str
    idle_timeout_minutes: int
    avatar_url: Optional[str]


class MeResponse(SessionUserResponse):
    # True si la pantalla está bloqueada: el resto de los endpoints responde 423.
    locked: bool


def _session_user(user: User) -> SessionUserResponse:
    """Serializa el usuario de la sesión.

    Args:
        user: Usuario autenticado.

    Returns:
        SessionUserResponse.
    """
    return SessionUserResponse(
        user_id=user.id,
        user_name=user.name,
        user_role=user.role.value,
        idle_timeout_minutes=user.idle_timeout_minutes,
        avatar_url=user_avatar_url(user),
    )


def _browser_label(request: Request) -> str:
    """Descripción corta del navegador para la lista de equipos.

    Args:
        request: Request HTTP.

    Returns:
        User-agent recortado (o "Navegador desconocido").
    """
    return (request.headers.get("user-agent") or "Navegador desconocido")[:200]


# ---------------------------------------------------------------------------
# Capa 1 — equipo autorizado con Google
# ---------------------------------------------------------------------------

@router.get("/device", response_model=DeviceStatusResponse)
def device_status(
    request: Request,
    response: Response,
    device: Optional[Device] = Depends(get_current_device),
    settings_repo: MariadbStoreSettingsRepository = Depends(get_store_settings_repo),
    config: AuthConfig = Depends(get_auth_config),
):
    """Indica si el navegador es un equipo autorizado vigente (y renueva su cookie)."""
    if device is None:
        return DeviceStatusResponse(authorized=False, google_email=None, expires_at=None)
    set_device_cookie(response, request.cookies[DEVICE_COOKIE], config)
    expires_at = device.expires_at(settings_repo.get().device_auth_days)
    return DeviceStatusResponse(
        authorized=True, google_email=device.google_email, expires_at=expires_at.isoformat()
    )


@router.get("/google/login")
async def google_login(request: Request, config: AuthConfig = Depends(get_auth_config)):
    """Redirige a Google para autorizar este navegador.

    Siempre muestra el selector de cuentas: en un equipo compartido no se usa
    en silencio la cuenta que haya quedado abierta en el navegador.
    """
    google = request.app.state.oauth.google
    return await google.authorize_redirect(
        request, config.google_redirect_uri, prompt="select_account"
    )


@router.get("/google/callback")
async def google_callback(
    request: Request,
    device_repo: MariadbDeviceRepository = Depends(get_device_repo),
    config: AuthConfig = Depends(get_auth_config),
):
    """Recibe la respuesta de Google, autoriza el equipo y vuelve a la app.

    Ante un error vuelve a ``/?device_error=<mensaje>`` para que la pantalla
    de ingreso lo muestre.
    """
    google = request.app.state.oauth.google
    try:
        token = await google.authorize_access_token(request)
        userinfo = token.get("userinfo") or {}
        device_token = AuthorizeDevice(device_repo, config.allowed_emails).execute(
            email=str(userinfo.get("email", "")),
            email_verified=bool(userinfo.get("email_verified")),
            google_sub=str(userinfo.get("sub", "")),
            label=_browser_label(request),
            previous_token=request.cookies.get(DEVICE_COOKIE),
        )
    except AccountNotAllowedError as exc:
        logger.warning("Cuenta Google rechazada: %s", exc)
        return RedirectResponse(f"/?device_error={quote(str(exc))}", status_code=303)
    except OAuthError as exc:
        logger.warning("Error en el login de Google: %s", exc)
        return RedirectResponse(
            f"/?device_error={quote('No se pudo completar el ingreso con Google.')}",
            status_code=303,
        )

    logger.info("Equipo autorizado por %s", userinfo.get("email"))
    redirect = RedirectResponse("/", status_code=303)
    set_device_cookie(redirect, device_token, config)
    clear_cookie(redirect, SESSION_COOKIE, config)
    return redirect


# ---------------------------------------------------------------------------
# Capa 2 — usuario + PIN
# ---------------------------------------------------------------------------

@router.get("/users", response_model=list[UserListItem])
def list_users(
    user_repo: MariadbUserRepository = Depends(get_user_repo),
    _device: Device = Depends(require_device),
):
    """Lista usuarios activos para el selector de login (solo equipos autorizados)."""
    return [
        UserListItem(id=u.id, name=u.name, role=u.role.value, avatar_url=user_avatar_url(u))
        for u in user_repo.get_all_active()
    ]


@router.get("/users/{user_id}/avatar", response_class=FileResponse)
def get_user_avatar(
    user_id: int,
    user_repo: MariadbUserRepository = Depends(get_user_repo),
    storage: LocalAvatarStorage = Depends(get_avatar_storage),
    _device: Device = Depends(require_device),
):
    """Devuelve la imagen del avatar de un usuario (solo equipos autorizados).

    La URL lleva la versión (``?v=``), así que se cachea como inmutable.

    Raises:
        HTTPException 404: El usuario no existe, no tiene avatar o falta el archivo.
    """
    user = user_repo.get_by_id(user_id)
    path = storage.resolve(user.avatar_filename if user else None)
    if path is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="El usuario no tiene avatar.")
    return FileResponse(
        path,
        media_type=AVATAR_MEDIA_TYPES[path.suffix.lstrip(".")],
        headers={
            "Cache-Control": "private, max-age=31536000, immutable",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/login", response_model=SessionUserResponse)
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    device: Device = Depends(require_device),
    user_repo: MariadbUserRepository = Depends(get_user_repo),
    session_repo: MariadbUserSessionRepository = Depends(get_user_session_repo),
    config: AuthConfig = Depends(get_auth_config),
):
    """Inicia sesión con usuario + PIN y setea la cookie de sesión.

    Si el navegador ya tenía una sesión (ej. un operador que pasa al panel de
    administrador), esa sesión se cierra al iniciar la nueva.

    Raises:
        HTTPException 401: Usuario o PIN incorrecto.
        HTTPException 429: Usuario bloqueado por intentos fallidos.
    """
    try:
        token, user = StartSession(VerifyUserPin(user_repo), session_repo).execute(
            device, body.user_id, body.pin
        )
    except AuthenticationError as exc:
        raise pin_error_to_http(exc) from exc
    EndSession(session_repo).execute(request.cookies.get(SESSION_COOKIE))
    set_session_cookie(response, token, config)
    return _session_user(user)


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    session_repo: MariadbUserSessionRepository = Depends(get_user_session_repo),
    config: AuthConfig = Depends(get_auth_config),
):
    """Cierra la sesión del operador (el equipo sigue autorizado)."""
    EndSession(session_repo).execute(request.cookies.get(SESSION_COOKIE))
    clear_cookie(response, SESSION_COOKIE, config)
    return {"detail": "Sesión cerrada."}


@router.get("/me", response_model=MeResponse)
def me(context: SessionContext = Depends(get_session_context)):
    """Sesión activa, aunque esté bloqueada (``locked``).

    Así, al recargar la página con la pantalla bloqueada, el cliente sabe de
    quién es la sesión y muestra el desbloqueo en vez del login.

    Raises:
        HTTPException 401: Sin sesión vigente en este equipo.
    """
    return MeResponse(**_session_user(context.user).model_dump(), locked=context.locked)


@router.post("/lock", status_code=status.HTTP_204_NO_CONTENT)
def lock(
    context: SessionContext = Depends(get_session_context),
    session_repo: MariadbUserSessionRepository = Depends(get_user_session_repo),
):
    """Bloquea la pantalla; la sesión sigue vigente hasta desbloquearla con PIN."""
    LockSession(session_repo).execute(context.session)


@router.post("/unlock", response_model=SessionUserResponse)
def unlock(
    body: UnlockRequest,
    context: SessionContext = Depends(get_session_context),
    user_repo: MariadbUserRepository = Depends(get_user_repo),
    session_repo: MariadbUserSessionRepository = Depends(get_user_session_repo),
):
    """Desbloquea la sesión con el PIN de su propio usuario.

    Raises:
        HTTPException 401: PIN incorrecto.
        HTTPException 429: Usuario bloqueado por intentos fallidos.
    """
    try:
        user = UnlockSession(VerifyUserPin(user_repo), session_repo).execute(
            context.session, body.pin
        )
    except AuthenticationError as exc:
        raise pin_error_to_http(exc) from exc
    return _session_user(user)
