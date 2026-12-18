"""Tests de la ruta base del despliegue (spec 001, RF-28).

En producción el POS se sirve en ``https://<dominio>/mi-comercio/``. nginx le
quita la ruta base a cada pedido, así que el backend solo la usa en lo que
devuelve al navegador: cookies, redirecciones del login con Google, URLs de
avatares y la documentación de la API. En la raíz (desarrollo) todo queda
como antes.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Optional

import pytest
from authlib.integrations.starlette_client import OAuthError
from fastapi import FastAPI, Response
from fastapi.testclient import TestClient
from starlette.middleware.sessions import SessionMiddleware

import main as main_module
from domain.models.device import Device
from domain.models.user import User, UserRole
from infrastructure.web import app as app_module
from infrastructure.web.dependencies import get_device_repo
from infrastructure.web.schemas import user_avatar_url
from infrastructure.web.security import (
    DEVICE_COOKIE,
    SESSION_COOKIE,
    AuthConfig,
    base_path_from_url,
    clear_cookie,
    load_auth_config,
    set_device_cookie,
    set_session_cookie,
)

_DOMAIN = "pos.ejemplo.com.ar"
_BASE = "/mi-comercio"
_ALLOWED = "dueno@ejemplo.com"


@pytest.fixture(autouse=True)
def _auth_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Define las variables obligatorias con valores falsos y la ruta base."""
    monkeypatch.setenv("SECRET_KEY", "x" * 48)
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "client-id-de-prueba")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "client-secret-de-prueba")
    monkeypatch.setenv("GOOGLE_ALLOWED_EMAILS", _ALLOWED)
    monkeypatch.setenv("PUBLIC_BASE_URL", f"https://{_DOMAIN}{_BASE}")
    monkeypatch.setenv("AVATARS_DIR", str(tmp_path / "avatars"))
    monkeypatch.delenv("COOKIE_SECURE", raising=False)


def _without_base_path(monkeypatch: pytest.MonkeyPatch) -> None:
    """Configura la app en la raíz del dominio, como en desarrollo."""
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://localhost:8000")


def _cookie_path(header: str) -> str:
    """Devuelve el atributo ``Path`` de un encabezado ``Set-Cookie``."""
    for part in header.split(";"):
        key, _, value = part.strip().partition("=")
        if key.lower() == "path":
            return value
    raise AssertionError(f"Set-Cookie sin Path: {header}")


# ---------------------------------------------------------------------------
# Ruta base a partir de PUBLIC_BASE_URL
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (f"https://{_DOMAIN}/mi-comercio", "/mi-comercio"),
        (f"https://{_DOMAIN}/mi-comercio/", "/mi-comercio"),
        (f"https://{_DOMAIN}", ""),
        (f"https://{_DOMAIN}/", ""),
        ("http://localhost:8000", ""),
        ("", ""),
    ],
)
def test_base_path_sale_del_path_de_public_base_url(url: str, expected: str) -> None:
    """La ruta base es el path de la URL pública, sin barra final."""
    assert base_path_from_url(url) == expected


def test_config_con_ruta_base(monkeypatch: pytest.MonkeyPatch) -> None:
    """Con ruta base, el callback de Google y el ``Path`` de las cookies la incluyen."""
    monkeypatch.setenv("PUBLIC_BASE_URL", f"https://{_DOMAIN}{_BASE}/")

    config = load_auth_config()

    assert config.base_path == _BASE
    assert config.cookie_path == _BASE
    assert config.google_redirect_uri == f"https://{_DOMAIN}{_BASE}/api/auth/google/callback"


def test_config_sin_ruta_base(monkeypatch: pytest.MonkeyPatch) -> None:
    """En la raíz, la ruta base queda vacía y las cookies valen para todo el sitio."""
    _without_base_path(monkeypatch)

    config = load_auth_config()

    assert config.base_path == ""
    assert config.cookie_path == "/"


# ---------------------------------------------------------------------------
# Cookies
# ---------------------------------------------------------------------------

_SETTERS = [(set_device_cookie, DEVICE_COOKIE), (set_session_cookie, SESSION_COOKIE)]


@pytest.mark.parametrize(("set_cookie", "name"), _SETTERS)
def test_cookies_usan_la_ruta_base(
    set_cookie: Callable[[Response, str, AuthConfig], None], name: str
) -> None:
    """``pos_device`` y ``pos_session`` se limitan a la ruta base."""
    response = Response()

    set_cookie(response, "token-de-prueba", load_auth_config())

    (header,) = response.headers.getlist("set-cookie")
    assert header.startswith(f"{name}=")
    assert _cookie_path(header) == _BASE


@pytest.mark.parametrize(("set_cookie", "name"), _SETTERS)
def test_cookies_sin_ruta_base_valen_para_todo_el_sitio(
    monkeypatch: pytest.MonkeyPatch,
    set_cookie: Callable[[Response, str, AuthConfig], None],
    name: str,
) -> None:
    """En la raíz, las cookies llevan ``Path=/`` como antes."""
    _without_base_path(monkeypatch)
    response = Response()

    set_cookie(response, "token-de-prueba", load_auth_config())

    (header,) = response.headers.getlist("set-cookie")
    assert _cookie_path(header) == "/"


def test_borrar_una_cookie_usa_la_misma_ruta() -> None:
    """El borrado usa el mismo ``Path``: si no, el navegador no borra la cookie."""
    response = Response()

    clear_cookie(response, SESSION_COOKIE, load_auth_config())

    (header,) = response.headers.getlist("set-cookie")
    assert header.startswith(f"{SESSION_COOKIE}=")
    assert _cookie_path(header) == _BASE


def test_cookie_del_estado_de_oauth_usa_la_ruta_base() -> None:
    """La cookie temporal del login con Google también se limita a la ruta base."""
    app = app_module.create_app()

    (middleware,) = [m for m in app.user_middleware if m.cls is SessionMiddleware]
    assert middleware.kwargs["path"] == _BASE


# ---------------------------------------------------------------------------
# Redirecciones del callback de Google
# ---------------------------------------------------------------------------

class _FakeDeviceRepo:
    """Repositorio de equipos en memoria: el callback solo guarda el equipo nuevo."""

    def __init__(self) -> None:
        self.saved: list[Device] = []

    def get_by_token_hash(self, token_hash: str) -> Optional[Device]:
        return None

    def save(self, device: Device) -> Device:
        self.saved.append(device)
        return device


class _FakeGoogle:
    """Cliente OAuth de Google falso: devuelve ``userinfo`` o falla."""

    def __init__(self, userinfo: Optional[dict[str, Any]] = None) -> None:
        self._userinfo = userinfo

    async def authorize_access_token(self, request: Any) -> dict[str, Any]:
        if self._userinfo is None:
            raise OAuthError(error="access_denied")
        return {"userinfo": self._userinfo}


def _client_with_google(google: _FakeGoogle) -> TestClient:
    """App con Google y el repositorio de equipos reemplazados por dobles."""
    app: FastAPI = app_module.create_app()
    app.state.oauth = SimpleNamespace(google=google)
    app.dependency_overrides[get_device_repo] = _FakeDeviceRepo
    return TestClient(app, follow_redirects=False)


def _userinfo(email: str) -> dict[str, Any]:
    return {"email": email, "email_verified": True, "sub": "google-sub-de-prueba"}


def test_callback_exitoso_vuelve_a_la_ruta_base() -> None:
    """Tras autorizar el equipo, vuelve a ``<ruta base>/`` con la cookie del equipo."""
    client = _client_with_google(_FakeGoogle(_userinfo(_ALLOWED)))

    response = client.get("/api/auth/google/callback")

    assert response.status_code == 303
    assert response.headers["location"] == f"{_BASE}/"
    paths = {
        header.split("=", 1)[0]: _cookie_path(header)
        for header in response.headers.get_list("set-cookie")
    }
    assert paths[DEVICE_COOKIE] == _BASE
    assert paths[SESSION_COOKIE] == _BASE


@pytest.mark.parametrize(
    "google",
    [_FakeGoogle(_userinfo("otra@ejemplo.com")), _FakeGoogle(None)],
    ids=["cuenta-no-habilitada", "error-de-google"],
)
def test_callback_con_error_vuelve_a_la_ruta_base(google: _FakeGoogle) -> None:
    """Una cuenta no habilitada o un error de Google vuelven a la ruta base con el mensaje."""
    client = _client_with_google(google)

    response = client.get("/api/auth/google/callback")

    assert response.status_code == 303
    assert response.headers["location"].startswith(f"{_BASE}/?device_error=")


def test_callback_sin_ruta_base_vuelve_a_la_raiz(monkeypatch: pytest.MonkeyPatch) -> None:
    """En la raíz, el callback vuelve a ``/`` como antes."""
    _without_base_path(monkeypatch)
    client = _client_with_google(_FakeGoogle(_userinfo(_ALLOWED)))

    response = client.get("/api/auth/google/callback")

    assert response.headers["location"] == "/"


# ---------------------------------------------------------------------------
# Avatares y documentación
# ---------------------------------------------------------------------------

def _user_with_avatar() -> User:
    return User(
        id=7,
        name="Ana",
        role=UserRole.OPERATOR,
        pin_hash="hash",
        avatar_filename="3f2a9c0e.webp",
    )


@pytest.mark.parametrize(
    ("base_path", "expected"),
    [
        (_BASE, f"{_BASE}/api/auth/users/7/avatar?v=3f2a9c0e"),
        ("", "/api/auth/users/7/avatar?v=3f2a9c0e"),
    ],
)
def test_avatar_url_incluye_la_ruta_base(base_path: str, expected: str) -> None:
    """``avatar_url`` se usa tal cual en ``<img src>``, así que lleva la ruta base."""
    assert user_avatar_url(_user_with_avatar(), base_path) == expected


def test_main_informa_la_ruta_base_a_uvicorn(monkeypatch: pytest.MonkeyPatch) -> None:
    """``main.py`` pasa la ruta base como ``root_path`` de uvicorn."""
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(main_module, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.setattr(main_module, "setup_logging", lambda: Path("pos.log"))
    monkeypatch.setattr(main_module.uvicorn, "run", lambda *args, **kwargs: calls.append(kwargs))
    monkeypatch.delenv("POS_RELOAD", raising=False)

    main_module.main()

    assert calls[0]["root_path"] == _BASE


def test_docs_piden_openapi_bajo_la_ruta_base() -> None:
    """Con ``root_path``, ``/api/docs`` pide el esquema en la ruta base y las rutas
    sin prefijo (como las deja nginx) siguen respondiendo."""
    client = TestClient(app_module.create_app(), root_path=_BASE)

    response = client.get("/api/docs")

    assert response.status_code == 200
    assert f"'{_BASE}/openapi.json'" in response.text
    assert client.get("/openapi.json").status_code == 200
