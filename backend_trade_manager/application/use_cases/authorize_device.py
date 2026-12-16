"""Casos de uso de la primera capa: autorizar, validar y revocar equipos.

Un navegador queda autorizado cuando alguien inicia sesión en él con una cuenta
Google permitida. El token del equipo se entrega una sola vez (para la cookie)
y en la base solo se guarda su hash. La autorización vence a los
``store_settings.device_auth_days`` días: después se vuelve a pedir Google.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Callable, Iterable, Optional

from backend_trade_manager.application.use_cases.errors import NotFoundError
from backend_trade_manager.domain.models.device import Device
from backend_trade_manager.domain.ports.auth_repository import (
    DeviceRepository,
    UserSessionRepository,
)
from backend_trade_manager.domain.ports.store_settings_repository import StoreSettingsRepository

#: Cada cuánto se actualiza ``last_seen_at`` (evita una escritura por request).
_TOUCH_INTERVAL = timedelta(minutes=5)


class AccountNotAllowedError(Exception):
    """La cuenta Google no está habilitada para autorizar equipos."""

    def __init__(self, email: str) -> None:
        super().__init__(f"La cuenta {email} no está habilitada para usar el sistema.")


def new_token() -> tuple[str, str]:
    """Genera un token aleatorio y su hash.

    Returns:
        ``(token, sha256_hex)``: el token va en la cookie; el hash, en la base.
    """
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    """Hash SHA-256 (hex) de un token de cookie.

    Args:
        token: Token en claro.

    Returns:
        64 caracteres hexadecimales.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def normalize_emails(emails: Iterable[str]) -> frozenset[str]:
    """Normaliza una lista de emails (minúsculas, sin espacios ni vacíos).

    Args:
        emails: Emails tal como vienen de la configuración.

    Returns:
        Conjunto normalizado.
    """
    return frozenset(e.strip().lower() for e in emails if e.strip())


class AuthorizeDevice:
    """Autoriza el navegador actual con una cuenta Google verificada.

    Args:
        device_repo: Persistencia de equipos.
        allowed_emails: Cuentas Google habilitadas (normalizadas).
        clock: Fuente de la hora actual.
    """

    def __init__(
        self,
        device_repo: DeviceRepository,
        allowed_emails: frozenset[str],
        clock: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._repo = device_repo
        self._allowed = allowed_emails
        self._clock = clock

    def execute(
        self,
        *,
        email: str,
        email_verified: bool,
        google_sub: str,
        label: str,
        previous_token: Optional[str] = None,
    ) -> str:
        """Registra el equipo y devuelve el token para su cookie.

        Si el navegador ya tenía una autorización (vencida o no), se revoca:
        cada navegador tiene una sola autorización vigente.

        Args:
            email: Email de la cuenta Google.
            email_verified: Si Google verificó el email.
            google_sub: Identificador estable de la cuenta.
            label: Descripción del navegador.
            previous_token: Token de la cookie anterior del navegador, si había.

        Returns:
            Token en claro del equipo (solo se entrega esta vez).

        Raises:
            AccountNotAllowedError: Si el email no está verificado o no está habilitado.
        """
        normalized = email.strip().lower()
        if not email_verified or normalized not in self._allowed:
            raise AccountNotAllowedError(email)
        now = self._clock()
        if previous_token:
            previous = self._repo.get_by_token_hash(hash_token(previous_token))
            if previous is not None and previous.is_active:
                previous.revoke(now)
                self._repo.save(previous)
        token, token_hash = new_token()
        self._repo.save(
            Device(
                token_hash=token_hash,
                google_email=normalized,
                google_sub=google_sub,
                label=label[:200],
                created_at=now,
                last_seen_at=now,
            )
        )
        return token


class ResolveDevice:
    """Obtiene el equipo vigente a partir del token de su cookie.

    Un equipo deja de valer si fue revocado, si venció su plazo
    (``store_settings.device_auth_days``) o si la cuenta que lo autorizó ya no
    está habilitada.

    Args:
        device_repo: Persistencia de equipos.
        settings_repo: Configuración del negocio (plazo de autorización).
        allowed_emails: Cuentas Google habilitadas (normalizadas).
        clock: Fuente de la hora actual.
    """

    def __init__(
        self,
        device_repo: DeviceRepository,
        settings_repo: StoreSettingsRepository,
        allowed_emails: frozenset[str],
        clock: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._repo = device_repo
        self._settings = settings_repo
        self._allowed = allowed_emails
        self._clock = clock

    def execute(self, token: Optional[str]) -> Optional[Device]:
        """Valida el token y registra el uso del equipo.

        Args:
            token: Valor de la cookie del equipo (None si no hay).

        Returns:
            El Device vigente, o None si el token no es válido.
        """
        if not token:
            return None
        device = self._repo.get_by_token_hash(hash_token(token))
        if device is None or device.google_email not in self._allowed:
            return None
        now = self._clock()
        if not device.is_valid(now, self._settings.get().device_auth_days):
            return None
        if now - device.last_seen_at >= _TOUCH_INTERVAL:
            device.last_seen_at = now
            self._repo.save(device)
        return device


class ListAuthorizedDevices:
    """Lista los equipos vigentes con su fecha de vencimiento.

    Args:
        device_repo: Persistencia de equipos.
        settings_repo: Configuración del negocio (plazo de autorización).
        clock: Fuente de la hora actual.
    """

    def __init__(
        self,
        device_repo: DeviceRepository,
        settings_repo: StoreSettingsRepository,
        clock: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._repo = device_repo
        self._settings = settings_repo
        self._clock = clock

    def execute(self) -> list[tuple[Device, datetime]]:
        """Devuelve los equipos sin revocar ni vencer.

        Returns:
            Pares ``(equipo, vence)``, el usado más recientemente primero.
        """
        days = self._settings.get().device_auth_days
        now = self._clock()
        return [
            (device, device.expires_at(days))
            for device in self._repo.list_active()
            if device.is_valid(now, days)
        ]


class RevokeDevice:
    """Revoca un equipo y cierra todas sus sesiones.

    Args:
        device_repo: Persistencia de equipos.
        session_repo: Persistencia de sesiones.
        clock: Fuente de la hora actual.
    """

    def __init__(
        self,
        device_repo: DeviceRepository,
        session_repo: UserSessionRepository,
        clock: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._devices = device_repo
        self._sessions = session_repo
        self._clock = clock

    def execute(self, device_id: int) -> None:
        """Revoca el equipo indicado (idempotente).

        Args:
            device_id: PK del equipo.

        Raises:
            NotFoundError: Si el equipo no existe.
        """
        device = self._devices.get_by_id(device_id)
        if device is None:
            raise NotFoundError(f"Equipo {device_id} no encontrado.")
        now = self._clock()
        device.revoke(now)
        self._devices.save(device)
        self._sessions.revoke_by_device(device_id, now)
