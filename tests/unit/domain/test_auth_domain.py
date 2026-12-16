"""Tests de autenticación en el dominio: sesión de usuario (inactividad, desbloqueo,
vencimiento) y equipo autorizado (vencimiento y revocación)."""

from datetime import datetime, timedelta

import pytest

from backend_trade_manager.domain.models.device import Device
from backend_trade_manager.domain.models.store_settings import (
    DEFAULT_DEVICE_AUTH_DAYS,
    MAX_DEVICE_AUTH_DAYS,
    MIN_DEVICE_AUTH_DAYS,
    StoreSettings,
)
from backend_trade_manager.domain.models.user_session import SESSION_MAX_AGE, UserSession


def test_session_idle_lock_unlock_and_expiry() -> None:
    """La sesión se bloquea al pasar el tiempo de inactividad del usuario, el
    desbloqueo cuenta como actividad y vence a las ``SESSION_MAX_AGE``."""
    start = datetime(2026, 12, 14, 8, 0)
    session = UserSession.start("hash", user_id=1, device_id=1, now=start)

    assert not session.is_locked(start + timedelta(minutes=19), idle_timeout_minutes=20)
    assert session.is_locked(start + timedelta(minutes=20), idle_timeout_minutes=20)
    # 0 = bloqueo por inactividad desactivado: solo bloquea el bloqueo explícito.
    assert not session.is_locked(start + timedelta(hours=11), idle_timeout_minutes=0)

    session.lock(start + timedelta(minutes=20))
    session.lock(start + timedelta(minutes=25))
    assert session.locked_at == start + timedelta(minutes=20)
    assert session.is_locked(start + timedelta(minutes=21), idle_timeout_minutes=60)
    later = start + timedelta(minutes=30)
    session.unlock(later)
    assert not session.is_locked(later, idle_timeout_minutes=20)

    assert session.is_valid(start + SESSION_MAX_AGE - timedelta(seconds=1))
    assert not session.is_valid(start + SESSION_MAX_AGE)
    session.revoke(later)
    assert not session.is_valid(later)


def test_device_expiry_and_revoke() -> None:
    """Un equipo vence a los ``auth_days`` de autorizado (con el plazo vigente) o al revocarlo;
    revocar dos veces no cambia la fecha."""
    now = datetime(2026, 12, 14, 8, 0)
    device = Device("hash", "a@b.com", "sub", "Chrome", created_at=now, last_seen_at=now)
    assert device.is_valid(now + timedelta(days=6, hours=23), auth_days=7)
    assert not device.is_valid(now + timedelta(days=7), auth_days=7)
    assert not device.is_valid(now + timedelta(days=3), auth_days=3)

    device.revoke(now)
    device.revoke(now + timedelta(hours=1))
    assert not device.is_active and device.revoked_at == now
    assert not device.is_valid(now, auth_days=7)


def test_store_settings_device_auth_days_range() -> None:
    """El plazo de autorización de equipos se valida entre el mínimo y el máximo."""
    settings = StoreSettings()
    assert settings.device_auth_days == DEFAULT_DEVICE_AUTH_DAYS
    settings.change_device_auth_days(MAX_DEVICE_AUTH_DAYS)
    assert settings.device_auth_days == MAX_DEVICE_AUTH_DAYS
    for invalid in (MIN_DEVICE_AUTH_DAYS - 1, MAX_DEVICE_AUTH_DAYS + 1):
        with pytest.raises(ValueError):
            settings.change_device_auth_days(invalid)
