"""Entry point del POS Web (v2.0).

Punto de entrada de la API web (FastAPI + uvicorn).
Configura logging, carga variables de entorno y lanza uvicorn.

Uso (desde la carpeta ``backend/``):
    poetry run python3 main.py
    DATABASE_URL=mysql+pymysql://user:pass@host:3306/comercio-db poetry run python3 main.py
    POS_WORKERS=4 poetry run python3 main.py
    POS_LOG_LEVEL=DEBUG poetry run python3 main.py
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

import uvicorn
from dotenv import load_dotenv

from infrastructure.web.logging_config import setup_logging
from infrastructure.web.security import base_path_from_url

_BACKEND_DIR = Path(__file__).resolve().parent


def main() -> None:
    """Inicia el servidor uvicorn con la app FastAPI."""
    load_dotenv(_BACKEND_DIR / ".env")
    log_path = setup_logging()

    logging.getLogger(__name__).info(
        "POS Web iniciando. Log: %s | PID: %d", log_path, os.getpid()
    )

    host = os.environ.get("POS_HOST", "127.0.0.1")
    port = int(os.environ.get("POS_PORT", "8000"))
    reload = os.environ.get("POS_RELOAD", "false").lower() == "true"
    # uvicorn ignora workers > 1 cuando reload está activo.
    workers = 1 if reload else int(os.environ.get("POS_WORKERS", "1"))
    # Ruta base del despliegue (spec 001, RF-28): nginx se la quita a cada
    # pedido; uvicorn la informa para que /api/docs pida <ruta base>/openapi.json.
    root_path = base_path_from_url(os.environ.get("PUBLIC_BASE_URL", ""))

    uvicorn.run(
        "infrastructure.web.app:create_app",
        factory=True,
        host=host,
        port=port,
        workers=workers,    # MariaDB soporta múltiples workers (POS_WORKERS)
        reload=reload,      # activar con POS_RELOAD=true en desarrollo
        # Vigilar solo backend/, se lance desde donde se lance.
        reload_dirs=[str(_BACKEND_DIR)] if reload else None,
        log_config=None,    # usamos nuestro propio logging configurado arriba
        root_path=root_path,
    )


if __name__ == "__main__":
    main()
