"""Reglas de dominio para unidades de medida y cantidades.

Las cantidades se representan siempre como ``Decimal`` con 3 decimales
(``NUMERIC(12,3)`` en la base de datos). La unidad de cada variante define
si la cantidad admite fracciones (venta por peso, volumen o longitud) o
debe ser un número entero de unidades.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Union

QUANTITY_QUANTUM = Decimal("0.001")
"""Precisión de las cantidades (3 decimales, igual que NUMERIC(12,3))."""

DEFAULT_UNIT = "UN"
"""Unidad por defecto: unidades discretas."""

MAX_UNIT_LENGTH = 10

FRACTIONAL_UNITS: frozenset[str] = frozenset({"KG", "GR", "LT", "ML", "MT", "CM", "M2"})
"""Unidades que admiten cantidades fraccionarias."""

QuantityInput = Union[Decimal, int, str]


def normalize_unit(unit: str) -> str:
    """Normaliza un código de unidad (mayúsculas, sin espacios).

    Args:
        unit: Código de unidad ingresado (ej: ``"kg"``, ``" un "``).

    Returns:
        Código normalizado (ej: ``"KG"``).

    Raises:
        ValueError: Si la unidad está vacía o supera 10 caracteres.
    """
    if unit is None or not str(unit).strip():
        raise ValueError("La unidad de medida no puede estar vacía.")
    normalized = str(unit).strip().upper()
    if len(normalized) > MAX_UNIT_LENGTH:
        raise ValueError(
            f"La unidad de medida no puede superar {MAX_UNIT_LENGTH} caracteres."
        )
    return normalized


def allows_fraction(unit: str) -> bool:
    """Indica si la unidad admite cantidades fraccionarias.

    Args:
        unit: Código de unidad (se normaliza internamente).

    Returns:
        True si la unidad es de peso/volumen/longitud (ej: KG, LT).
    """
    return normalize_unit(unit) in FRACTIONAL_UNITS


def to_quantity(value: QuantityInput) -> Decimal:
    """Convierte un valor a cantidad Decimal cuantizada a 0.001 (ROUND_HALF_UP).

    Args:
        value: Cantidad como Decimal, int o str. Nunca float.

    Returns:
        Decimal con 3 decimales.

    Raises:
        TypeError: Si el tipo no es soportado (ej: float).
        ValueError: Si el valor no es numérico.
    """
    if isinstance(value, bool) or not isinstance(value, (Decimal, int, str)):
        raise TypeError(f"Tipo no soportado para cantidad: {type(value)!r}")
    try:
        raw = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except InvalidOperation as exc:
        raise ValueError(f"Cantidad inválida: {value!r}") from exc
    if not raw.is_finite():
        raise ValueError(f"Cantidad inválida: {value!r}")
    return raw.quantize(QUANTITY_QUANTUM, rounding=ROUND_HALF_UP)


def validate_quantity(unit: str, value: QuantityInput) -> Decimal:
    """Valida una cantidad a vender/mover según la unidad de la variante.

    Args:
        unit: Código de unidad de la variante.
        value: Cantidad solicitada.

    Returns:
        Cantidad cuantizada a 3 decimales.

    Raises:
        ValueError: Si la cantidad no es positiva o es fraccionaria en una
            unidad discreta.
    """
    quantity = to_quantity(value)
    if quantity <= Decimal("0"):
        raise ValueError(f"La cantidad debe ser mayor a cero: {quantity}")
    if not allows_fraction(unit) and quantity != quantity.to_integral_value():
        raise ValueError(
            f"La unidad '{normalize_unit(unit)}' no admite cantidades fraccionarias: {quantity}"
        )
    return quantity
