"""Configuración de logging del POS Web.

Escribe en ``~/.local/share/<comercio>/pos.log`` (rotación diaria, 7 días) y
en stderr, donde ``<comercio>`` es ``POS_COMPANY_NAME`` normalizado (ver
``company.py``). El nivel se controla con ``POS_LOG_LEVEL``.
"""

from __future__ import annotations

import logging
import logging.handlers
import os
import sys
from pathlib import Path

from infrastructure.web.company import company_slug, get_company_name

_configured_log_path: Path | None = None


def setup_logging() -> Path:
    """Configura logging con rotación diaria.

    Escribe en ``~/.local/share/<comercio>/pos.log`` con rotación que
    conserva los últimos 7 días. ``<comercio>`` es el nombre del comercio
    normalizado (``company_slug``). El nivel se controla con ``POS_LOG_LEVEL``
    (default: ``INFO``).

    Es idempotente: si el proceso ya fue configurado, no agrega handlers de
    nuevo. Se llama desde ``main.main()`` (proceso padre) y desde
    ``create_app()``, que uvicorn ejecuta dentro de cada worker cuando
    ``POS_WORKERS > 1`` (los workers son procesos nuevos y no heredan la
    configuración del padre).

    Returns:
        Ruta al archivo de log activo.
    """
    global _configured_log_path
    if _configured_log_path is not None:
        return _configured_log_path

    log_dir = Path.home() / ".local" / "share" / company_slug(get_company_name())
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "pos.log"

    level = getattr(logging, os.environ.get("POS_LOG_LEVEL", "INFO").upper(), logging.INFO)

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.handlers.TimedRotatingFileHandler(
        log_path,
        when="midnight",
        backupCount=7,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    stderr_handler = logging.StreamHandler(sys.stderr)
    stderr_handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    root_logger.addHandler(file_handler)
    root_logger.addHandler(stderr_handler)

    # Silenciar logs verbosos de librerías externas
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("alembic").setLevel(logging.WARNING)

    _configured_log_path = log_path
    return log_path
