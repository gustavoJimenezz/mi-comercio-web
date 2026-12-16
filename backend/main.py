"""Entry point del POS Web (v2.0).

Punto de entrada de la API web (FastAPI + uvicorn).
Configura logging, carga variables de entorno y lanza uvicorn.

Uso (desde la carpeta ``backend/``):
    poetry run python3 main.py
    DATABASE_URL=mysql+pymysql://user:pass@host:3306/kiosco_pos poetry run python3 main.py
    POS_WORKERS=4 poetry run python3 main.py
    POS_LOG_LEVEL=DEBUG poetry run python3 main.py

También funciona desde la raíz del repo con ``poetry run python3 -m backend.main``.
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parent
_ROOT_DIR = _BACKEND_DIR.parent

# Al ejecutar ``python3 main.py`` dentro de backend/, Python agrega backend/ al
# sys.path y no la raíz del repo, por lo que ``import backend`` fallaría. Los
# procesos hijos de uvicorn (reload / workers) heredan este sys.path.
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

import uvicorn  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

from backend.infrastructure.web.logging_config import setup_logging  # noqa: E402


def main() -> None:
    """Inicia el servidor uvicorn con la app FastAPI."""
    load_dotenv(_ROOT_DIR / ".env")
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
        "backend.infrastructure.web.app:create_app",
        factory=True,
        host=host,
        port=port,
        workers=workers,    # MariaDB soporta múltiples workers (POS_WORKERS)
        reload=reload,      # activar con POS_RELOAD=true en desarrollo
        # Vigilar solo backend/, se lance desde donde se lance.
        reload_dirs=[str(_BACKEND_DIR)] if reload else None,
        log_config=None,    # usamos nuestro propio logging configurado arriba
    )


if __name__ == "__main__":
    main()
