"""Coincidencia aproximada de texto para el buscador del POS.

Funciones puras (sin SQLAlchemy) que puntúan qué tan bien una consulta
coincide con una variante, tolerando:

- mayúsculas y acentos ("azucar" ≈ "Azúcar");
- palabras en cualquier orden ("cola coca" ≈ "Coca Cola");
- prefijos ("choco" ≈ "Chocolates");
- errores de tipeo ("alfajr" ≈ "Alfajor") mediante similitud de trigramas.

Todas las palabras de la consulta deben coincidir con algún campo
(nombre, presentación, categoría o código); si una no llega al umbral,
el candidato se descarta.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from typing import Hashable, Iterable, Optional, TypeVar

#: Similitud mínima que cada palabra de la consulta debe alcanzar.
MATCH_THRESHOLD = 0.5

#: Largo mínimo de una palabra para aplicar similitud por trigramas.
_FUZZY_MIN_LENGTH = 3

_NON_ALNUM = re.compile(r"[^a-z0-9]+")

# Peso de cada campo: una coincidencia en el nombre vale más que en la categoría.
_WEIGHT_NAME = 1.0
_WEIGHT_LABEL = 0.9
_WEIGHT_CATEGORY = 0.8
_WEIGHT_BARCODE = 1.0

_BONUS_BARCODE_EXACT = 2.0
_BONUS_BARCODE_PREFIX = 0.5
_BONUS_NAME_PREFIX = 0.3

K = TypeVar("K", bound=Hashable)


@dataclass(frozen=True)
class SearchFields:
    """Textos de una variante sobre los que se busca.

    Attributes:
        name: Nombre del producto.
        label: Presentación de la variante.
        category: Nombre de la categoría (si tiene).
        barcode: Código de barras (si tiene).
    """

    name: str
    label: str = ""
    category: Optional[str] = None
    barcode: Optional[str] = None


def normalize(text: Optional[str]) -> str:
    """Pasa a minúsculas, quita acentos y deja solo letras, dígitos y espacios.

    Args:
        text: Texto original (None se trata como vacío).

    Returns:
        Texto normalizado. Ej: "Azúcar  Ledesma 1kg" → "azucar ledesma 1kg".
    """
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    without_marks = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return _NON_ALNUM.sub(" ", without_marks).strip()


def tokenize(text: Optional[str]) -> list[str]:
    """Divide el texto normalizado en palabras.

    Args:
        text: Texto original.

    Returns:
        Lista de palabras normalizadas (sin vacías).
    """
    return normalize(text).split()


@lru_cache(maxsize=20_000)
def _trigrams(word: str) -> frozenset[str]:
    """Trigramas de una palabra con relleno (estilo pg_trgm).

    Args:
        word: Palabra normalizada.

    Returns:
        Conjunto de trigramas. Ej: "sal" → {"  s", " sa", "sal", "al "}.
    """
    padded = f"  {word} "
    return frozenset(padded[i : i + 3] for i in range(len(padded) - 2))


def token_similarity(query_token: str, word: str) -> float:
    """Similitud entre una palabra de la consulta y una palabra del candidato.

    Args:
        query_token: Palabra normalizada de la consulta.
        word: Palabra normalizada del candidato.

    Returns:
        1.0 si ``word`` empieza con la consulta, 0.9 si la contiene y, si no,
        el coeficiente de Dice sobre trigramas (0..1). Las consultas de menos
        de 3 caracteres solo admiten prefijo/contención.
    """
    if word.startswith(query_token):
        return 1.0
    if len(query_token) < _FUZZY_MIN_LENGTH:
        return 0.0
    if query_token in word:
        return 0.9
    a, b = _trigrams(query_token), _trigrams(word)
    return 2 * len(a & b) / (len(a) + len(b))


def score_candidate(query: str, fields: SearchFields) -> Optional[float]:
    """Puntúa un candidato contra la consulta.

    Cada palabra de la consulta toma su mejor similitud ponderada entre las
    palabras de los campos. El puntaje es el promedio más bonificaciones por
    código exacto, código por prefijo y nombre que empieza con la consulta.

    Args:
        query: Texto ingresado por el usuario.
        fields: Textos de la variante.

    Returns:
        Puntaje (mayor = más relevante) o None si alguna palabra de la
        consulta no alcanza ``MATCH_THRESHOLD``.
    """
    query_tokens = tokenize(query)
    if not query_tokens:
        return None

    weighted_words = [
        (word, weight)
        for text, weight in (
            (fields.name, _WEIGHT_NAME),
            (fields.label, _WEIGHT_LABEL),
            (fields.category, _WEIGHT_CATEGORY),
            (fields.barcode, _WEIGHT_BARCODE),
        )
        for word in tokenize(text)
    ]
    if not weighted_words:
        return None

    total = 0.0
    for token in query_tokens:
        best = 0.0
        for word, weight in weighted_words:
            similarity = token_similarity(token, word)
            if similarity >= MATCH_THRESHOLD:
                best = max(best, similarity * weight)
        if best == 0.0:
            return None
        total += best
    score = total / len(query_tokens)

    compact_query = query.strip()
    barcode = (fields.barcode or "").strip()
    if barcode and compact_query:
        if barcode == compact_query:
            score += _BONUS_BARCODE_EXACT
        elif barcode.startswith(compact_query):
            score += _BONUS_BARCODE_PREFIX
    if normalize(fields.name).startswith(normalize(query)):
        score += _BONUS_NAME_PREFIX
    return score


def rank_candidates(
    query: str, candidates: Iterable[tuple[K, SearchFields]], limit: int
) -> list[K]:
    """Ordena candidatos por relevancia y descarta los que no coinciden.

    Args:
        query: Texto ingresado por el usuario.
        candidates: Pares ``(clave, campos)``.
        limit: Máximo de claves a devolver.

    Returns:
        Claves de los mejores candidatos, de mayor a menor puntaje; a igual
        puntaje, por nombre y presentación.
    """
    scored: list[tuple[float, str, str, K]] = []
    for key, fields in candidates:
        score = score_candidate(query, fields)
        if score is not None:
            scored.append((score, normalize(fields.name), normalize(fields.label), key))
    scored.sort(key=lambda item: (-item[0], item[1], item[2]))
    return [item[3] for item in scored[:limit]]
