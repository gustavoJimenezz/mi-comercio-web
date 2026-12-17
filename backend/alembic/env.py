from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

# Importamos el metadata de nuestro esquema para habilitar autogenerate.
# Alembic compara este metadata contra el estado actual de la DB para
# generar migraciones automáticas con `alembic revision --autogenerate`.
from infrastructure.persistence.database import get_database_url
from infrastructure.persistence.tables import metadata as target_metadata

from pathlib import Path

from dotenv import load_dotenv

# Cargar variables de entorno desde backend/.env
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

config = context.config

# La URL sale solo de DATABASE_URL: si falta, falla en vez de usar un valor
# por defecto y migrar otra base. ConfigParser interpreta "%", por eso se
# escapa (contraseñas codificadas en la URL).
config.set_main_option("sqlalchemy.url", get_database_url().replace("%", "%%"))


if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Índices creados con DDL específico de MariaDB (no representables en metadata).
_UNMANAGED_INDEXES = {"ix_products_name_fulltext"}


def include_object(obj, name, type_, reflected, compare_to):
    """Excluye de autogenerate/check los objetos gestionados fuera de metadata.

    Args:
        obj: Objeto de esquema.
        name: Nombre del objeto.
        type_: Tipo ("table", "index", ...).
        reflected: True si proviene de la DB.
        compare_to: Objeto equivalente en metadata (o None).

    Returns:
        False para el índice FULLTEXT de ``products.name``; True en otro caso.
    """
    return not (type_ == "index" and name in _UNMANAGED_INDEXES)


def run_migrations_offline() -> None:
    """Ejecuta migraciones en modo 'offline' (sin conexión activa a la DB).

    Útil para generar scripts SQL que luego se aplican manualmente.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        include_object=include_object,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Ejecuta migraciones en modo 'online' (con conexión activa a la DB)."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            include_object=include_object,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
