"""Entidad de dominio PaymentMethod (medio de pago configurable).

Los medios de pago dejan de ser un enum fijo: cada negocio define los suyos
(efectivo, débito, crédito, transferencia, QR, cuenta corriente…).
El código ``CASH`` está reservado para el efectivo físico: es el único
medio que suma al efectivo esperado en el arqueo de caja.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

CASH_CODE = "CASH"
"""Código reservado del medio de pago en efectivo."""

_CODE_PATTERN = re.compile(r"^[A-Z0-9_]{1,30}$")


@dataclass
class PaymentMethod:
    """Medio de pago aceptado por el negocio.

    Attributes:
        code: Código único en mayúsculas (ej: ``CASH``, ``DEBIT``, ``QR_MP``).
        name: Nombre visible (ej: "Efectivo").
        is_active: False si el medio fue deshabilitado.
        id: PK asignada por la DB.
    """

    code: str
    name: str
    is_active: bool = True
    id: Optional[int] = field(default=None, compare=False)

    def __post_init__(self) -> None:
        """Normaliza y valida los campos.

        Raises:
            ValueError: Si el código o el nombre son inválidos.
        """
        self.code = (self.code or "").strip().upper()
        if not _CODE_PATTERN.match(self.code):
            raise ValueError(
                "El código del medio de pago debe tener 1-30 caracteres [A-Z0-9_]."
            )
        self.name = (self.name or "").strip()
        if not self.name:
            raise ValueError("El nombre del medio de pago no puede estar vacío.")
        if len(self.name) > 80:
            raise ValueError("El nombre del medio de pago no puede superar 80 caracteres.")

    @property
    def is_cash(self) -> bool:
        """Indica si el medio es efectivo (afecta el efectivo esperado).

        Returns:
            True si ``code == CASH``.
        """
        return self.code == CASH_CODE
