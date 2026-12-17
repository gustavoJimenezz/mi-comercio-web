"""Nombre del comercio que usa el backend para identificarse (spec 001, RF-25).

El nombre sale de ``POS_COMPANY_NAME``, así el mismo código sirve a cualquier
cliente sin nombres fijos. En la imagen Docker toma por defecto el valor de
``VITE_COMPANY_NAME`` (el que muestra el frontend), y ``backend.env`` lo puede
reemplazar.
"""

from __future__ import annotations

import os
import re
import unicodedata

#: Nombre que se usa si ``POS_COMPANY_NAME`` no está definida o está vacía.
DEFAULT_COMPANY_NAME = "POS"

#: Versión normalizada que se usa si el nombre no tiene letras ni números.
_DEFAULT_SLUG = "pos"

_NON_ALPHANUMERIC = re.compile(r"[^a-z0-9]+")


def get_company_name() -> str:
    """Lee el nombre del comercio del entorno.

    Returns:
        El valor de ``POS_COMPANY_NAME`` sin espacios alrededor, o
        ``DEFAULT_COMPANY_NAME`` si no está definida o queda vacía.
    """
    return os.environ.get("POS_COMPANY_NAME", "").strip() or DEFAULT_COMPANY_NAME


def company_slug(name: str) -> str:
    """Normaliza un nombre para usarlo en rutas de archivos.

    Pasa a minúsculas, quita los acentos y reemplaza todo lo que no sea letra
    o número por un guion, sin guiones repetidos ni en los extremos.
    Ejemplos: «Almacén Don José» → ``almacen-don-jose``, «Kiosco 24/7» →
    ``kiosco-24-7``.

    Args:
        name: Nombre del comercio.

    Returns:
        El nombre normalizado, o ``pos`` si no queda ninguna letra ni número.
    """
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    slug = _NON_ALPHANUMERIC.sub("-", ascii_name.lower()).strip("-")
    return slug or _DEFAULT_SLUG
