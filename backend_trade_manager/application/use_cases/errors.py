"""Errores de aplicación compartidos por los casos de uso.

Los routers traducen estos errores a códigos HTTP:
``NotFoundError`` → 404, ``ConflictError`` → 409, ``ValueError`` → 400/422.
"""

from __future__ import annotations


class NotFoundError(LookupError):
    """La entidad solicitada no existe."""


class ConflictError(ValueError):
    """La operación entra en conflicto con el estado actual."""


class NoOpenCashCloseError(ConflictError):
    """No hay una caja abierta: no se puede registrar la operación."""
