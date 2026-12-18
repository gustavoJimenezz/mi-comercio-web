"""Configuración de autenticación: variables de entorno, cookies y cliente OAuth de Google.

Dos capas:

1. **Equipo** (cookie ``pos_device``): el navegador se autoriza iniciando sesión
   con una cuenta Google habilitada en ``GOOGLE_ALLOWED_EMAILS``.
2. **Operador** (cookie ``pos_session``): usuario + PIN sobre un equipo autorizado.

Ambas cookies llevan solo un token aleatorio; las sesiones viven en la base.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import urlsplit

from authlib.integrations.starlette_client import OAuth
from fastapi import Response

from application.use_cases.authorize_device import normalize_emails

DEVICE_COOKIE = "pos_device"
SESSION_COOKIE = "pos_session"
OAUTH_STATE_COOKIE = "pos_oauth"

#: Vida de la cookie del equipo. Los navegadores limitan las cookies a 400 días;
#: se renueva en cada uso, así que en la práctica dura hasta que se revoque.
DEVICE_COOKIE_MAX_AGE = 400 * 24 * 60 * 60

_GOOGLE_METADATA_URL = "https://accounts.google.com/.well-known/openid-configuration"


@dataclass(frozen=True)
class AuthConfig:
    """Configuración de autenticación leída del entorno.

    Attributes:
        secret_key: Firma la cookie temporal del flujo OAuth.
        google_client_id: Client ID del cliente OAuth "Web" de Google.
        google_client_secret: Client secret de ese cliente.
        allowed_emails: Cuentas Google que pueden autorizar equipos.
        public_base_url: URL pública de la app (sin barra final), base del redirect.
            Puede incluir una ruta base: ``https://<dominio>/mi-comercio``.
        cookie_secure: Si las cookies llevan la bandera ``Secure`` (solo HTTPS).
    """

    secret_key: str
    google_client_id: str
    google_client_secret: str
    allowed_emails: frozenset[str]
    public_base_url: str
    cookie_secure: bool

    @property
    def google_redirect_uri(self) -> str:
        """URI de retorno a registrar en Google Cloud."""
        return f"{self.public_base_url}/api/auth/google/callback"

    @property
    def base_path(self) -> str:
        """Ruta base del despliegue (spec 001, RF-28): ``/mi-comercio``, o ``""`` en la raíz."""
        return base_path_from_url(self.public_base_url)

    @property
    def cookie_path(self) -> str:
        """``Path`` de las cookies: la ruta base, o ``/`` en la raíz."""
        return self.base_path or "/"


def base_path_from_url(url: str) -> str:
    """Extrae la ruta base de una URL pública.

    nginx le quita la ruta base a cada pedido antes de pasarlo a la app, así
    que el backend solo la usa en lo que devuelve al navegador: cookies,
    redirecciones y URLs de imágenes.

    Args:
        url: URL pública, por ejemplo ``https://<dominio>/mi-comercio/``.

    Returns:
        La ruta sin barra final (``/mi-comercio``), o ``""`` si no tiene.
    """
    return urlsplit(url.strip()).path.rstrip("/")


def _required_env(name: str) -> str:
    """Lee una variable de entorno obligatoria.

    Args:
        name: Nombre de la variable.

    Returns:
        Su valor, sin espacios alrededor.

    Raises:
        RuntimeError: Si no está definida o está vacía.
    """
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} no está definida. Ver backend/.env.example.")
    return value


def load_auth_config() -> AuthConfig:
    """Lee y valida la configuración de autenticación.

    La app no arranca sin ella: un ``SECRET_KEY`` por defecto o una lista de
    cuentas vacía dejarían el sistema abierto o inutilizable.

    Returns:
        AuthConfig validada.

    Raises:
        RuntimeError: Si falta una variable o tiene un valor inválido.
    """
    secret_key = _required_env("SECRET_KEY")
    if len(secret_key) < 32:
        raise RuntimeError("SECRET_KEY debe tener al menos 32 caracteres.")
    allowed = normalize_emails(_required_env("GOOGLE_ALLOWED_EMAILS").split(","))
    if not allowed:
        raise RuntimeError("GOOGLE_ALLOWED_EMAILS no tiene ninguna cuenta.")
    public_base_url = _required_env("PUBLIC_BASE_URL").rstrip("/")
    if not public_base_url.startswith(("https://", "http://localhost", "http://127.0.0.1")):
        raise RuntimeError(
            "PUBLIC_BASE_URL debe ser https:// (Google no acepta http salvo en localhost)."
        )
    return AuthConfig(
        secret_key=secret_key,
        google_client_id=_required_env("GOOGLE_CLIENT_ID"),
        google_client_secret=_required_env("GOOGLE_CLIENT_SECRET"),
        allowed_emails=allowed,
        public_base_url=public_base_url,
        cookie_secure=os.environ.get("COOKIE_SECURE", "true").strip().lower() != "false",
    )


def create_oauth(config: AuthConfig) -> OAuth:
    """Crea el cliente OpenID Connect de Google.

    Args:
        config: Configuración de autenticación.

    Returns:
        Registro OAuth con el cliente ``google``.
    """
    oauth = OAuth()
    oauth.register(
        name="google",
        client_id=config.google_client_id,
        client_secret=config.google_client_secret,
        server_metadata_url=_GOOGLE_METADATA_URL,
        client_kwargs={"scope": "openid email"},
    )
    return oauth


def set_device_cookie(response: Response, token: str, config: AuthConfig) -> None:
    """Setea (o renueva) la cookie del equipo.

    Args:
        response: Respuesta HTTP.
        token: Token en claro del equipo.
        config: Configuración (bandera ``Secure`` y ruta base).
    """
    response.set_cookie(
        DEVICE_COOKIE,
        token,
        max_age=DEVICE_COOKIE_MAX_AGE,
        httponly=True,
        secure=config.cookie_secure,
        samesite="lax",
        path=config.cookie_path,
    )


def set_session_cookie(response: Response, token: str, config: AuthConfig) -> None:
    """Setea la cookie de sesión (de sesión del navegador: sin ``max_age``).

    El vencimiento real lo controla la tabla ``user_sessions``.

    Args:
        response: Respuesta HTTP.
        token: Token en claro de la sesión.
        config: Configuración (bandera ``Secure`` y ruta base).
    """
    response.set_cookie(
        SESSION_COOKIE,
        token,
        httponly=True,
        secure=config.cookie_secure,
        samesite="lax",
        path=config.cookie_path,
    )


def clear_cookie(response: Response, name: str, config: AuthConfig) -> None:
    """Borra una cookie de autenticación.

    Args:
        response: Respuesta HTTP.
        name: Nombre de la cookie.
        config: Configuración (bandera ``Secure`` y ruta base).
    """
    response.delete_cookie(name, path=config.cookie_path, secure=config.cookie_secure, httponly=True, samesite="lax")
