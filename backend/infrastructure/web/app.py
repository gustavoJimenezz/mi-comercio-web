"""FastAPI application factory para el POS web (v2.0).

Crea y configura la aplicación FastAPI con:
- Lifespan: configure_mappings, engine MariaDB, verificación de esquema
- Autenticación en dos capas (equipo autorizado con Google + sesión con PIN
  en la base); ``SessionMiddleware`` solo guarda el estado temporal de OAuth
- CORS para desarrollo con Vite (:5173)
- Todos los routers registrados bajo /api/
- Archivos estáticos del bundle React (frontend/dist/)
"""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from sqlalchemy import Engine
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from infrastructure.persistence.database import (
    create_mariadb_engine,
    create_session_factory,
    get_database_url,
)
from infrastructure.persistence.mappings import configure_mappings
from infrastructure.storage.local_avatar_storage import (
    LocalAvatarStorage,
    load_avatars_dir,
)
from infrastructure.web.company import get_company_name
from infrastructure.web.logging_config import setup_logging
from infrastructure.web.routers import admin, auth, cash, import_, pos, reports, settings
from infrastructure.web.security import (
    OAUTH_STATE_COOKIE,
    create_oauth,
    load_auth_config,
)

logger = logging.getLogger(__name__)

_ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


def _verify_schema_is_current(engine: Engine) -> None:
    """Verifica que la base de datos esté en la última revisión de Alembic.

    Las migraciones no se aplican al arrancar: con varios workers de uvicorn
    cada proceso las ejecutaría en paralelo. Deben correrse una sola vez antes
    de levantar el servidor con ``poetry run alembic upgrade head``.

    Args:
        engine: Engine conectado a la base MariaDB.

    Raises:
        RuntimeError: Si la revisión de la base no coincide con el head del
            repositorio de migraciones (migraciones pendientes o base sin
            inicializar).
    """
    from alembic.config import Config
    from alembic.runtime.migration import MigrationContext
    from alembic.script import ScriptDirectory

    expected = set(ScriptDirectory.from_config(Config(str(_ALEMBIC_INI))).get_heads())
    with engine.connect() as connection:
        current = set(MigrationContext.configure(connection).get_current_heads())

    if current != expected:
        raise RuntimeError(
            f"Esquema de base de datos desactualizado (actual: {sorted(current) or 'vacío'}, "
            f"esperado: {sorted(expected)}). Ejecutá `poetry run alembic upgrade head` "
            "antes de iniciar el servidor."
        )
    logger.info("Esquema de base de datos al día (revisión %s).", ", ".join(sorted(current)))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan handler: inicializa la DB al arrancar, limpia al apagar."""
    database_url = get_database_url()
    engine = create_mariadb_engine(database_url)
    logger.info("Conectando a MariaDB: %s", engine.url.render_as_string(hide_password=True))

    # Las migraciones se aplican fuera del arranque; aquí solo se verifica.
    try:
        _verify_schema_is_current(engine)
    except Exception:
        engine.dispose()
        raise

    configure_mappings()
    session_factory = create_session_factory(engine)

    app.state.engine = engine
    app.state.session_factory = session_factory

    logger.info("POS Web listo (PID %d).", os.getpid())
    yield

    # Shutdown: cerrar el engine limpiamente
    engine.dispose()
    logger.info("Engine de base de datos cerrado.")


def create_app() -> FastAPI:
    """Factory que crea y configura la aplicación FastAPI.

    Returns:
        FastAPI app lista para ser ejecutada por uvicorn.

    Raises:
        RuntimeError: Si falta la configuración de autenticación
            (``SECRET_KEY``, ``GOOGLE_*``, ``PUBLIC_BASE_URL``).
    """
    setup_logging()
    auth_config = load_auth_config()

    app = FastAPI(
        title=get_company_name(),
        version="2.0.0",
        description="API REST del punto de venta",
        lifespan=lifespan,
        # Deshabilitar docs en producción si se quiere; dejarlos habilitados es útil
        docs_url="/api/docs",
        redoc_url="/api/redoc",
    )

    app.state.auth_config = auth_config
    app.state.oauth = create_oauth(auth_config)
    avatars_dir = load_avatars_dir()
    app.state.avatar_storage = LocalAvatarStorage(avatars_dir)
    logger.info("Avatares de usuarios en %s", avatars_dir)

    # --- Middlewares --------------------------------------------------------
    # Solo para el state/nonce del login con Google (10 min). Las sesiones de
    # usuario viven en la tabla user_sessions, no en esta cookie.
    app.add_middleware(
        SessionMiddleware,
        secret_key=auth_config.secret_key,
        session_cookie=OAUTH_STATE_COOKIE,
        max_age=600,
        path=auth_config.cookie_path,
        same_site="lax",
        https_only=auth_config.cookie_secure,
    )

    # CORS: permitir Vite dev server en desarrollo (:5173)
    # En producción el frontend se sirve desde el mismo origen, CORS no es necesario
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # --- Routers ------------------------------------------------------------
    app.include_router(auth.router)
    app.include_router(pos.router)
    app.include_router(cash.router)
    app.include_router(reports.router)
    app.include_router(admin.router)
    app.include_router(import_.router)
    app.include_router(settings.router)

    # --- Static files (bundle React) ----------------------------------------
    # En desarrollo: Vite sirve el frontend en :5173 con proxy a /api → :8000
    # En producción: el bundle generado por `npm run build` se monta aquí
    frontend_dist = Path(__file__).parent.parent.parent.parent / "frontend" / "dist"
    if frontend_dist.exists():
        app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")
        logger.info("Sirviendo frontend desde %s", frontend_dist)
    else:
        logger.warning(
            "frontend/dist/ no encontrado. "
            "Ejecutá `cd frontend && npm run build` para generar el bundle React."
        )

    return app
