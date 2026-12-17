"""Tests de la configuración de autenticación en producción (spec 001, RF-5).

Fijan que, con la configuración de producción, las cookies viajan solo por
HTTPS y no son accesibles desde JavaScript, y que la app no arranca con una
URL pública http fuera de localhost.
"""

from __future__ import annotations

from typing import Callable

import pytest
from fastapi import Response

from infrastructure.web.security import (
    DEVICE_COOKIE,
    SESSION_COOKIE,
    AuthConfig,
    load_auth_config,
    set_device_cookie,
    set_session_cookie,
)

_DOMAIN = "pos.ejemplo.com.ar"


@pytest.fixture(autouse=True)
def _auth_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Define las variables obligatorias con valores falsos.

    Borra ``COOKIE_SECURE`` para que el entorno del desarrollador no influya.
    """
    monkeypatch.setenv("SECRET_KEY", "x" * 48)
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "client-id-de-prueba")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "client-secret-de-prueba")
    monkeypatch.setenv("GOOGLE_ALLOWED_EMAILS", "dueno@ejemplo.com")
    monkeypatch.setenv("PUBLIC_BASE_URL", f"https://{_DOMAIN}")
    monkeypatch.delenv("COOKIE_SECURE", raising=False)


def test_cookie_secure_es_true_si_cookie_secure_no_esta_definida() -> None:
    """Sin ``COOKIE_SECURE``, las cookies llevan ``Secure`` por defecto."""
    assert load_auth_config().cookie_secure is True


@pytest.mark.parametrize(
    "url",
    [f"http://{_DOMAIN}", "http://192.168.1.10:8000"],
)
def test_falla_si_public_base_url_es_http_fuera_de_localhost(
    monkeypatch: pytest.MonkeyPatch, url: str
) -> None:
    """Una URL pública http que no sea localhost impide arrancar."""
    monkeypatch.setenv("PUBLIC_BASE_URL", url)

    with pytest.raises(RuntimeError, match="debe ser https"):
        load_auth_config()


def test_google_redirect_uri_usa_el_dominio_https(monkeypatch: pytest.MonkeyPatch) -> None:
    """El callback de Google se arma con el dominio https, sin barra doble."""
    monkeypatch.setenv("PUBLIC_BASE_URL", f"https://{_DOMAIN}/")

    config = load_auth_config()

    assert config.google_redirect_uri == f"https://{_DOMAIN}/api/auth/google/callback"


@pytest.mark.parametrize(
    ("set_cookie", "name"),
    [(set_device_cookie, DEVICE_COOKIE), (set_session_cookie, SESSION_COOKIE)],
)
def test_cookies_de_equipo_y_sesion_son_secure_y_httponly(
    set_cookie: Callable[[Response, str, AuthConfig], None], name: str
) -> None:
    """Las cookies ``pos_device`` y ``pos_session`` llevan ``Secure`` y ``HttpOnly``."""
    response = Response()

    set_cookie(response, "token-de-prueba", load_auth_config())

    headers = response.headers.getlist("set-cookie")
    assert len(headers) == 1
    assert headers[0].startswith(f"{name}=token-de-prueba")
    attributes = {part.strip().lower() for part in headers[0].split(";")}
    assert "secure" in attributes
    assert "httponly" in attributes
