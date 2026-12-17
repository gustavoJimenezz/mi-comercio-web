"""Configuración del motor de base de datos SQLAlchemy para MariaDB.

Centraliza la creación del Engine y la fábrica de sesiones.
No importa nada del dominio; es infraestructura pura.
"""

from __future__ import annotations

import os

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool

_ALLOWED_URL_PREFIXES = ("mysql+pymysql://", "mariadb+pymysql://")


def get_database_url() -> str:
    """Lee ``DATABASE_URL`` del entorno y valida que apunte a MariaDB.

    Es la única fuente de la URL de conexión: la usan la app al arrancar y
    Alembic al migrar, así ninguno cae en un valor por defecto.

    Returns:
        URL de conexión SQLAlchemy (``mysql+pymysql://...``).

    Raises:
        RuntimeError: Si la variable no está definida o no usa el dialecto
            MySQL/MariaDB con PyMySQL.
    """
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError(
            "DATABASE_URL no está definida. Formato esperado: "
            "mysql+pymysql://user:password@host:3306/comercio-db"
        )
    if not database_url.startswith(_ALLOWED_URL_PREFIXES):
        raise RuntimeError(
            "DATABASE_URL debe apuntar a MariaDB (mysql+pymysql:// o mariadb+pymysql://)."
        )
    return database_url


def create_mariadb_engine(connection_url: str, echo: bool = False) -> Engine:
    """Crea un Engine SQLAlchemy para el servidor MariaDB central.

    Args:
        connection_url: URL de conexión MariaDB con driver PyMySQL. Formato:
            ``mysql+pymysql://user:password@host:port/database?charset=utf8mb4``
        echo: Si True, loguea todas las sentencias SQL generadas. Solo para
            desarrollo; nunca activar en producción.

    Returns:
        Engine configurado con pool de conexiones.

    Note:
        - ``pool_pre_ping=True``: verifica la salud de la conexión antes de
          entregarla al llamador. Previene errores silenciosos en kioscos que
          quedan inactivos varias horas (conexiones muertas por timeout del server).
        - ``pool_recycle=3600``: descarta y recrea conexiones cada hora para
          evitar el error "MySQL server has gone away".
        - ``pool_size=5`` + ``max_overflow=10`` por proceso worker de uvicorn.
          Con N workers el máximo de conexiones es N × 15; verificar que no
          supere ``max_connections`` del servidor MariaDB.
    """
    return create_engine(
        connection_url,
        poolclass=QueuePool,
        pool_size=5,
        max_overflow=10,
        pool_timeout=30,
        pool_pre_ping=True,
        pool_recycle=3600,
        echo=echo,
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Crea la fábrica de sesiones SQLAlchemy vinculada al engine dado.

    Args:
        engine: Engine configurado con ``create_mariadb_engine``.

    Returns:
        ``sessionmaker`` configurado. Usar como context manager::

            SessionFactory = create_session_factory(engine)
            with SessionFactory() as session:
                repo = MariadbProductRepository(session)
                product = repo.get_by_barcode("7790895000115")
                session.commit()

    Note:
        - ``autoflush=False``: evita flushes automáticos inesperados durante la
          construcción de objetos en los casos de uso.
        - ``autocommit=False``: el commit es responsabilidad explícita del
          llamador (principio de Unidad de Trabajo).
    """
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)
