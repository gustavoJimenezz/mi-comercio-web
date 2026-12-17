"""Tests del nombre del comercio configurable (spec 001, RF-25)."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest

from infrastructure.web import app as app_module
from infrastructure.web import logging_config
from infrastructure.web.company import (
    DEFAULT_COMPANY_NAME,
    company_slug,
    get_company_name,
)


@pytest.mark.parametrize("value", [None, "", "   "])
def test_nombre_por_defecto_si_la_variable_falta_o_esta_vacia(
    monkeypatch: pytest.MonkeyPatch, value: str | None
) -> None:
    """Sin ``POS_COMPANY_NAME`` (o vacía) el nombre es ``POS``."""
    if value is None:
        monkeypatch.delenv("POS_COMPANY_NAME", raising=False)
    else:
        monkeypatch.setenv("POS_COMPANY_NAME", value)

    assert get_company_name() == DEFAULT_COMPANY_NAME == "POS"


def test_devuelve_el_nombre_configurado_sin_espacios(monkeypatch: pytest.MonkeyPatch) -> None:
    """Devuelve el nombre tal cual, sin los espacios de los extremos."""
    monkeypatch.setenv("POS_COMPANY_NAME", "  Almacén Don José \n")

    assert get_company_name() == "Almacén Don José"


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Almacén Don José", "almacen-don-jose"),
        ("Kiosco 24/7", "kiosco-24-7"),
        ("  --Ferretería   El Tornillo!!  ", "ferreteria-el-tornillo"),
        ("ÑANDÚ", "nandu"),
        ("POS", "pos"),
        ("¡¿/// ???", "pos"),
        ("", "pos"),
    ],
)
def test_company_slug_normaliza_para_rutas(name: str, expected: str) -> None:
    """Minúsculas, sin acentos, guiones simples y ``pos`` si no queda nada."""
    assert company_slug(name) == expected


@pytest.fixture
def _fresh_logging(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[Path]:
    """Deja ``setup_logging`` sin configurar, con HOME temporal.

    Al terminar quita los handlers que agregó y restaura el estado del logger raíz.

    Yields:
        El HOME temporal.
    """
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(logging_config, "_configured_log_path", None)
    root = logging.getLogger()
    handlers_before = list(root.handlers)
    level_before = root.level
    yield tmp_path
    for handler in root.handlers[:]:
        if handler not in handlers_before:
            root.removeHandler(handler)
            handler.close()
    root.setLevel(level_before)


def test_logs_en_la_carpeta_del_comercio(
    monkeypatch: pytest.MonkeyPatch, _fresh_logging: Path
) -> None:
    """Los logs van a ``~/.local/share/<nombre normalizado>/pos.log``."""
    monkeypatch.setenv("POS_COMPANY_NAME", "Almacén Don José")

    log_path = logging_config.setup_logging()

    assert log_path == _fresh_logging / ".local" / "share" / "almacen-don-jose" / "pos.log"
    assert log_path.parent.is_dir()


def test_titulo_de_la_api_es_el_nombre_del_comercio(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """``/api/docs`` muestra el nombre del comercio y una descripción genérica."""
    monkeypatch.setenv("POS_COMPANY_NAME", "Almacén Don José")
    monkeypatch.setenv("SECRET_KEY", "x" * 48)
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "client-id-de-prueba")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "client-secret-de-prueba")
    monkeypatch.setenv("GOOGLE_ALLOWED_EMAILS", "dueno@ejemplo.com")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://pos.ejemplo.com.ar")
    monkeypatch.setenv("AVATARS_DIR", str(tmp_path / "avatars"))
    # Sin efectos sobre el logging global ni sobre el HOME real.
    monkeypatch.setattr(app_module, "setup_logging", lambda: tmp_path / "pos.log")

    app = app_module.create_app()

    assert app.title == "Almacén Don José"
    assert "kiosco" not in app.description.lower()
