"""Tests de ``get_database_url``: única fuente de la URL de MariaDB."""

from __future__ import annotations

import pytest

from infrastructure.persistence.database import get_database_url


def test_falla_si_database_url_no_esta_definida(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sin la variable no hay valor por defecto: lanza RuntimeError."""
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(RuntimeError, match="no está definida"):
        get_database_url()


def test_falla_si_database_url_esta_vacia(monkeypatch: pytest.MonkeyPatch) -> None:
    """Una variable vacía o con espacios cuenta como no definida."""
    monkeypatch.setenv("DATABASE_URL", "   ")

    with pytest.raises(RuntimeError, match="no está definida"):
        get_database_url()


def test_falla_si_el_dialecto_no_es_mariadb(monkeypatch: pytest.MonkeyPatch) -> None:
    """Solo se aceptan URLs mysql+pymysql:// o mariadb+pymysql://."""
    monkeypatch.setenv("DATABASE_URL", "sqlite:///pos.db")

    with pytest.raises(RuntimeError, match="debe apuntar a MariaDB"):
        get_database_url()


@pytest.mark.parametrize(
    "url",
    [
        "mysql+pymysql://pos:secreta@localhost:3306/comercio-db?charset=utf8mb4",
        "mariadb+pymysql://pos:secreta@db:3306/comercio-db",
    ],
)
def test_devuelve_la_url_valida_sin_espacios(
    monkeypatch: pytest.MonkeyPatch, url: str
) -> None:
    """Devuelve la URL tal cual, sin los espacios de los extremos."""
    monkeypatch.setenv("DATABASE_URL", f"  {url}\n")

    assert get_database_url() == url
