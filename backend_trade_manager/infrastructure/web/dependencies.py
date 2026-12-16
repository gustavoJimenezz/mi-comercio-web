"""Dependency injection para FastAPI.

Provee sesiones SQLAlchemy, repositorios y validación de autenticación
como dependencias inyectables en los routers.
"""

from __future__ import annotations

from typing import Generator, Optional

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from backend_trade_manager.application.use_cases.authenticate_user import (
    AuthenticationError,
    NotAdminError,
    PinLockedError,
    VerifyUserPin,
)
from backend_trade_manager.application.use_cases.authorize_device import ResolveDevice
from backend_trade_manager.application.use_cases.authorize_supervisor import (
    AuthorizeSupervisor,
    SupervisorRequiredError,
)
from backend_trade_manager.application.use_cases.user_session import (
    ResolveSession,
    SessionContext,
)
from backend_trade_manager.domain.models.device import Device
from backend_trade_manager.domain.models.user import UserRole
from backend_trade_manager.domain.ports.user_repository import UserRepository
from backend_trade_manager.infrastructure.persistence.mariadb_auth_repository import (
    MariadbDeviceRepository,
    MariadbUserSessionRepository,
)

from backend_trade_manager.infrastructure.persistence.mariadb_payment_method_repository import (
    MariadbPaymentMethodRepository,
)
from backend_trade_manager.infrastructure.persistence.mariadb_product_repository import (
    MariadbProductRepository,
    MariadbVariantRepository,
)
from backend_trade_manager.infrastructure.persistence.mariadb_stock_movement_repository import (
    MariadbStockMovementRepository,
)
from backend_trade_manager.infrastructure.persistence.mariadb_store_settings_repository import (
    MariadbStoreSettingsRepository,
)
from backend_trade_manager.infrastructure.persistence.mariadb_cash_repository import (
    MariadbCashRepository,
)
from backend_trade_manager.infrastructure.persistence.mariadb_sale_repository import (
    MariadbSaleRepository,
)
from backend_trade_manager.infrastructure.persistence.mariadb_user_repository import (
    MariadbUserRepository,
)
from backend_trade_manager.infrastructure.persistence.mariadb_category_repository import (
    MariaDbCategoryRepository,
)
from backend_trade_manager.infrastructure.storage.local_avatar_storage import LocalAvatarStorage
from backend_trade_manager.infrastructure.web.schemas import SupervisorCredentials
from backend_trade_manager.infrastructure.web.security import (
    DEVICE_COOKIE,
    SESSION_COOKIE,
    AuthConfig,
)


def get_session(request: Request) -> Generator[Session, None, None]:
    """Provee una sesión SQLAlchemy por request.

    Obtiene la ``session_factory`` del estado de la app (inicializado en el
    lifespan de ``app.py``). La sesión se cierra automáticamente al finalizar
    el request, con rollback si ocurre una excepción no manejada.

    Yields:
        Session SQLAlchemy activa para el request.
    """
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        try:
            yield session
        except Exception:
            session.rollback()
            raise


def get_user_repo(session: Session = Depends(get_session)) -> MariadbUserRepository:
    """Provee el repositorio de usuarios."""
    return MariadbUserRepository(session)


def get_avatar_storage(request: Request) -> LocalAvatarStorage:
    """Provee el almacenamiento de avatares creado en ``create_app``.

    Args:
        request: Request actual.

    Returns:
        LocalAvatarStorage de ``app.state``.
    """
    return request.app.state.avatar_storage


def get_store_settings_repo(
    session: Session = Depends(get_session),
) -> MariadbStoreSettingsRepository:
    """Provee el repositorio de configuración del negocio."""
    return MariadbStoreSettingsRepository(session)


def get_auth_config(request: Request) -> AuthConfig:
    """Provee la configuración de autenticación cargada al crear la app.

    Returns:
        AuthConfig de ``app.state``.
    """
    return request.app.state.auth_config


def get_device_repo(session: Session = Depends(get_session)) -> MariadbDeviceRepository:
    """Provee el repositorio de equipos autorizados."""
    return MariadbDeviceRepository(session)


def get_user_session_repo(
    session: Session = Depends(get_session),
) -> MariadbUserSessionRepository:
    """Provee el repositorio de sesiones de usuario."""
    return MariadbUserSessionRepository(session)


def get_current_device(
    request: Request,
    device_repo: MariadbDeviceRepository = Depends(get_device_repo),
    settings_repo: MariadbStoreSettingsRepository = Depends(get_store_settings_repo),
    config: AuthConfig = Depends(get_auth_config),
) -> Optional[Device]:
    """Resuelve el equipo autorizado del request, si lo hay.

    Returns:
        Device vigente, o None si el navegador no está autorizado, fue
        revocado o venció su plazo.
    """
    return ResolveDevice(device_repo, settings_repo, config.allowed_emails).execute(
        request.cookies.get(DEVICE_COOKIE)
    )


def require_device(device: Optional[Device] = Depends(get_current_device)) -> Device:
    """Exige que el navegador sea un equipo autorizado.

    Raises:
        HTTPException 401: Si el equipo no está autorizado (o fue revocado).
    """
    if device is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=(
                "Este equipo no está autorizado o su autorización venció. "
                "Ingresá con una cuenta Google habilitada."
            ),
        )
    return device


def get_session_context(
    request: Request,
    device: Device = Depends(require_device),
    session_repo: MariadbUserSessionRepository = Depends(get_user_session_repo),
    user_repo: MariadbUserRepository = Depends(get_user_repo),
) -> SessionContext:
    """Resuelve la sesión del request contra la base, aunque esté bloqueada.

    Lo usan los endpoints de bloqueo/desbloqueo; el resto usa ``require_auth``.

    Raises:
        HTTPException 401: Si no hay sesión vigente en este equipo.
    """
    context = ResolveSession(session_repo, user_repo).execute(
        device, request.cookies.get(SESSION_COOKIE)
    )
    if context is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No autenticado. Inicie sesión primero.",
        )
    return context


def require_auth(context: SessionContext = Depends(get_session_context)) -> dict:
    """Verifica que el request tenga una sesión de usuario vigente y desbloqueada.

    El rol se lee de ``users`` en cada request (no de la cookie): un usuario
    desactivado o con el rol cambiado lo nota al instante.

    Returns:
        Dict con ``user_id``, ``user_name`` y ``user_role``.

    Raises:
        HTTPException 401: Si no hay sesión vigente.
        HTTPException 423: Si la pantalla está bloqueada.
    """
    if context.locked:
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Sesión bloqueada. Ingresá tu PIN para continuar.",
        )
    user = context.user
    return {"user_id": user.id, "user_name": user.name, "user_role": user.role.value}


def require_admin(auth: dict = Depends(require_auth)) -> dict:
    """Verifica que el usuario autenticado tenga rol ADMIN.

    Args:
        auth: Dict de sesión provisto por ``require_auth``.

    Returns:
        El mismo dict de sesión si el rol es admin.

    Raises:
        HTTPException 403: Si el usuario no es ADMIN.
    """
    if auth.get("user_role") != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Se requiere rol ADMIN para esta operación.",
        )
    return auth


def pin_error_to_http(exc: Exception) -> HTTPException:
    """Traduce los errores de verificación de PIN a respuestas HTTP.

    Args:
        exc: ``PinLockedError``, ``AuthenticationError``, ``NotAdminError`` o
            ``SupervisorRequiredError``.

    Returns:
        HTTPException 429 (bloqueado por intentos), 403 (no es admin o falta
        autorización) o 401 (PIN incorrecto).
    """
    if isinstance(exc, PinLockedError):
        return HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc))
    if isinstance(exc, (NotAdminError, SupervisorRequiredError)):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc))


def resolve_supervisor(
    auth: dict,
    supervisor: Optional[SupervisorCredentials],
    user_repo: UserRepository,
) -> Optional[int]:
    """Valida la autorización de un supervisor para una acción sensible.

    Args:
        auth: Sesión de quien opera (``require_auth``).
        supervisor: Credenciales del admin que autoriza (None si no se enviaron).
        user_repo: Repositorio de usuarios.

    Returns:
        ``None`` si quien opera es admin; si no, el id del admin que autorizó.

    Raises:
        HTTPException 401/403/429: Ver ``pin_error_to_http``.
    """
    try:
        return AuthorizeSupervisor(VerifyUserPin(user_repo)).execute(
            operator_is_admin=auth["user_role"] == UserRole.ADMIN.value,
            supervisor_user_id=supervisor.user_id if supervisor else None,
            supervisor_pin=supervisor.pin if supervisor else None,
        )
    except (AuthenticationError, NotAdminError, SupervisorRequiredError) as exc:
        raise pin_error_to_http(exc) from exc


def get_product_repo(session: Session = Depends(get_session)) -> MariadbProductRepository:
    """Provee el repositorio de productos para la sesión actual."""
    return MariadbProductRepository(session)


def get_variant_repo(session: Session = Depends(get_session)) -> MariadbVariantRepository:
    """Provee el repositorio de variantes vendibles."""
    return MariadbVariantRepository(session)


def get_payment_method_repo(
    session: Session = Depends(get_session),
) -> MariadbPaymentMethodRepository:
    """Provee el repositorio de medios de pago."""
    return MariadbPaymentMethodRepository(session)


def get_stock_movement_repo(
    session: Session = Depends(get_session),
) -> MariadbStockMovementRepository:
    """Provee el repositorio de movimientos de stock."""
    return MariadbStockMovementRepository(session)


def get_cash_repo(session: Session = Depends(get_session)) -> MariadbCashRepository:
    """Provee el repositorio de arqueos de caja."""
    return MariadbCashRepository(session)


def get_sale_repo(session: Session = Depends(get_session)) -> MariadbSaleRepository:
    """Provee el repositorio de ventas."""
    return MariadbSaleRepository(session)


def get_category_repo(session: Session = Depends(get_session)) -> MariaDbCategoryRepository:
    """Provee el repositorio de categorías."""
    return MariaDbCategoryRepository(session)
