"""Entry point del POS Web (v2.0).

Punto de entrada de la API web (FastAPI + uvicorn).
Configura logging, carga variables de entorno y lanza uvicorn.

Uso:
    poetry run python3 web_main.py
    DATABASE_URL=mysql+pymysql://user:pass@host:3306/kiosco_pos poetry run python3 web_main.py
    POS_WORKERS=4 poetry run python3 web_main.py
    POS_LOG_LEVEL=DEBUG poetry run python3 web_main.py
"""

from __future__ import annotations

import logging
import os

import uvicorn
from dotenv import load_dotenv

from backend_trade_manager.infrastructure.web.logging_config import setup_logging


def main() -> None:
    """Inicia el servidor uvicorn con la app FastAPI."""
    load_dotenv()
    log_path = setup_logging()

    logging.getLogger(__name__).info(
        "POS Web iniciando. Log: %s | PID: %d", log_path, os.getpid()
    )

    host = os.environ.get("POS_HOST", "127.0.0.1")
    port = int(os.environ.get("POS_PORT", "8000"))
    reload = os.environ.get("POS_RELOAD", "false").lower() == "true"
    # uvicorn ignora workers > 1 cuando reload está activo.
    workers = 1 if reload else int(os.environ.get("POS_WORKERS", "1"))

    uvicorn.run(
        "backend_trade_manager.infrastructure.web.app:create_app",
        factory=True,
        host=host,
        port=port,
        workers=workers,    # MariaDB soporta múltiples workers (POS_WORKERS)
        reload=reload,      # activar con POS_RELOAD=true en desarrollo
        log_config=None,    # usamos nuestro propio logging configurado arriba
    )


if __name__ == "__main__":
    main()
