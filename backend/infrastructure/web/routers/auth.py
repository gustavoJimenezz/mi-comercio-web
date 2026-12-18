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
    PUT  /api/auth/me               — edita el perfil propio (pide el PIN actual)
    POST /api/auth/me/verify-pin    — verifica el PIN actual (puerta del panel de perfil)
    POST /api/auth/me/avatar        — sube la foto propia (pide el PIN actual)
    POST /api/auth/lock             — bloquea la pantalla
    POST /api/auth/unlock           — desbloquea con el PIN del usuario de la sesión
"""

from __future__ import annotations

import logging
from typing import Optional
from urllib.parse import quote

from authlib.integrations.base_client.errors import OAuthError
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile, status
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from application.use_cases.authenticate_user import (
    AuthenticationError,
    PinLockedError,
    VerifyUserPin,
)
from application.use_cases.authorize_device import (
    AccountNotAllowedError,
    AuthorizeDevice,
)
from application.use_cases.manage_own_profile import (
    SetOwnAvatar,
    UpdateOwnProfile,
    VerifyOwnPin,
)
from application.use_cases.manage_user_avatar import (
    AVATAR_MEDIA_TYPES,
    MAX_AVATAR_BYTES,
)
from application.use_cases.manage_users import MAX_IDLE_TIMEOUT_MINUTES
from application.use_cases.user_session import (
    EndSession,
    LockSession,
    SessionContext,
    StartSession,
    UnlockSession,
)
from domain.models.device import Device
from domain.models.user import IDLE_TIMEOUT_DISABLED, User
from infrastructure.persistence.mariadb_auth_repository import (
    MariadbDeviceRepository,
    MariadbUserSessionRepository,
)
from infrastructure.persistence.mariadb_store_settings_repository import (
    MariadbStoreSettingsRepository,
)
from infrastructure.persistence.mariadb_user_repository import (
    MariadbUserRepository,
)
from infrastructure.storage.local_avatar_storage import LocalAvatarStorage
from infrastructure.web.dependencies import (
    get_auth_config,
    get_avatar_storage,
    get_current_device,
    get_device_repo,
    get_session,
    get_session_context,
    get_store_settings_repo,
    get_user_repo,
    get_user_session_repo,
    pin_error_to_http,
    require_auth,
    require_device,
)
from infrastructure.web.schemas import user_avatar_url
from infrastructure.web.security import (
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


class VerifyPinRequest(BaseModel):
    pin: str = Field(min_length=1, max_length=32)


class UpdateProfileRequest(BaseModel):
    # PIN actual: se verifica en cada guardado. El resto es opcional.
    current_pin: str = Field(min_length=1, max_length=32)
    name: Optional[str] = Field(default=None, max_length=200)
    # 0 desactiva el bloqueo por inactividad (solo desde el perfil propio).
    idle_timeout_minutes: Optional[int] = Field(
        default=None, ge=IDLE_TIMEOUT_DISABLED, le=MAX_IDLE_TIMEOUT_MINUTES
    )
    new_pin: Optional[str] = Field(default=None, max_length=32)
    remove_avatar: bool = False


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


def _session_user(user: User, base_path: str) -> SessionUserResponse:
    """Serializa el usuario de la sesión.

    Args:
        user: Usuario autenticado.
        base_path: Ruta base del despliegue, para ``avatar_url``.

    Returns:
        SessionUserResponse.
    """
    return SessionUserResponse(
        user_id=user.id,
        user_name=user.name,
        user_role=user.role.value,
        idle_timeout_minutes=user.idle_timeout_minutes,
        avatar_url=user_avatar_url(user, base_path),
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

    Ante un error vuelve a ``<ruta base>/?device_error=<mensaje>`` para que la
    pantalla de ingreso lo muestre (spec 001, RF-28).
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
        return RedirectResponse(
            f"{config.base_path}/?device_error={quote(str(exc))}", status_code=303
        )
    except OAuthError as exc:
        logger.warning("Error en el login de Google: %s", exc)
        return RedirectResponse(
            f"{config.base_path}/?device_error={quote('No se pudo completar el ingreso con Google.')}",
            status_code=303,
        )

    logger.info("Equipo autorizado por %s", userinfo.get("email"))
    redirect = RedirectResponse(f"{config.base_path}/", status_code=303)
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
    config: AuthConfig = Depends(get_auth_config),
):
    """Lista usuarios activos para el selector de login (solo equipos autorizados)."""
    return [
        UserListItem(
            id=u.id,
            name=u.name,
            role=u.role.value,
            avatar_url=user_avatar_url(u, config.base_path),
        )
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
    return _session_user(user, config.base_path)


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
def me(
    context: SessionContext = Depends(get_session_context),
    config: AuthConfig = Depends(get_auth_config),
):
    """Sesión activa, aunque esté bloqueada (``locked``).

    Así, al recargar la página con la pantalla bloqueada, el cliente sabe de
    quién es la sesión y muestra el desbloqueo en vez del login.

    Raises:
        HTTPException 401: Sin sesión vigente en este equipo.
    """
    user = _session_user(context.user, config.base_path)
    return MeResponse(**user.model_dump(), locked=context.locked)


# ---------------------------------------------------------------------------
# Perfil propio (pide el PIN actual)
# ---------------------------------------------------------------------------

def _profile_error(session: Session, exc: Exception) -> HTTPException:
    """Hace rollback y traduce los errores de la edición del perfil.

    Un PIN incorrecto es 403 y no 401: el cliente trata todo 401 como sesión
    caída y la cerraría.

    Args:
        session: Sesión SQLAlchemy del request.
        exc: Error del caso de uso.

    Returns:
        HTTPException 429 (bloqueado por intentos), 403 (PIN incorrecto) o 400
        (datos inválidos).
    """
    session.rollback()
    if isinstance(exc, PinLockedError):
        return HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc))
    if isinstance(exc, AuthenticationError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="PIN incorrecto.")
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.post("/me/verify-pin", status_code=status.HTTP_204_NO_CONTENT)
def verify_own_pin(
    body: VerifyPinRequest,
    session: Session = Depends(get_session),
    user_repo: MariadbUserRepository = Depends(get_user_repo),
    auth: dict = Depends(require_auth),
):
    """Verifica el PIN del usuario de la sesión antes de abrir su perfil.

    Raises:
        HTTPException 403: PIN incorrecto.
        HTTPException 429: Usuario bloqueado por intentos fallidos.
    """
    try:
        VerifyOwnPin(VerifyUserPin(user_repo)).execute(auth["user_id"], body.pin)
    except AuthenticationError as exc:
        raise _profile_error(session, exc) from exc


@router.put("/me", response_model=SessionUserResponse)
def update_own_profile(
    body: UpdateProfileRequest,
    session: Session = Depends(get_session),
    user_repo: MariadbUserRepository = Depends(get_user_repo),
    storage: LocalAvatarStorage = Depends(get_avatar_storage),
    auth: dict = Depends(require_auth),
    config: AuthConfig = Depends(get_auth_config),
):
    """Edita nombre, bloqueo de pantalla y PIN propios, o quita la foto.

    Raises:
        HTTPException 400: Nombre vacío o repetido, PIN nuevo que no es de 4 dígitos.
        HTTPException 403: PIN actual incorrecto.
        HTTPException 429: Usuario bloqueado por intentos fallidos.
    """
    try:
        user = UpdateOwnProfile(user_repo, VerifyUserPin(user_repo), storage).execute(
            auth["user_id"],
            body.current_pin,
            name=body.name,
            idle_timeout_minutes=body.idle_timeout_minutes,
            new_pin=body.new_pin,
            remove_avatar=body.remove_avatar,
        )
    except (AuthenticationError, ValueError) as exc:
        raise _profile_error(session, exc) from exc
    return _session_user(user, config.base_path)


@router.post("/me/avatar", response_model=SessionUserResponse)
def upload_own_avatar(
    file: UploadFile = File(...),
    current_pin: str = Form(..., min_length=1, max_length=32),
    session: Session = Depends(get_session),
    user_repo: MariadbUserRepository = Depends(get_user_repo),
    storage: LocalAvatarStorage = Depends(get_avatar_storage),
    auth: dict = Depends(require_auth),
    config: AuthConfig = Depends(get_auth_config),
):
    """Sube o reemplaza la foto del usuario de la sesión.

    Raises:
        HTTPException 400: Archivo vacío, de más de 1 MB o que no es JPG/PNG/WEBP.
        HTTPException 403: PIN actual incorrecto.
        HTTPException 429: Usuario bloqueado por intentos fallidos.
    """
    # Se lee un byte de más para detectar el exceso sin cargar archivos enormes.
    content = file.file.read(MAX_AVATAR_BYTES + 1)
    try:
        user = SetOwnAvatar(user_repo, VerifyUserPin(user_repo), storage).execute(
            auth["user_id"], current_pin, content
        )
    except (AuthenticationError, ValueError) as exc:
        raise _profile_error(session, exc) from exc
    return _session_user(user, config.base_path)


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
    config: AuthConfig = Depends(get_auth_config),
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
    return _session_user(user, config.base_path)
