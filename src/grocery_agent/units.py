from __future__ import annotations

import re
from decimal import Decimal

_NUM = r"(\d+(?:[.,]\d+)?)"
_UNIT = r"(kg|kilo|kilogram|g|gram|gr|l|liter|ltr|ml|cl|cc|stuks?|stk|pack|pak|st)"

_PATTERN = re.compile(rf"{_NUM}\s*{_UNIT}\b", re.IGNORECASE)


UNIT_ALIASES: dict[str, str] = {
    "kg": "kg",
    "kilo": "kg",
    "kilogram": "kg",
    "g": "g",
    "gram": "g",
    "gr": "g",
    "l": "l",
    "liter": "l",
    "ltr": "l",
    "ml": "ml",
    "cl": "cl",
    "cc": "ml",
    "stuks": "stuks",
    "stuk": "stuks",
    "stk": "stuks",
    "st": "stuks",
    "pack": "stuks",
    "pak": "stuks",
}


def parse_pack(text: str) -> tuple[Decimal | None, str | None]:
    """Pull the first (size, unit) pair out of a free-text description."""
    if not text:
        return (None, None)
    m = _PATTERN.search(text)
    if not m:
        return (None, None)
    size = Decimal(m.group(1).replace(",", "."))
    unit = UNIT_ALIASES.get(m.group(2).lower(), m.group(2).lower())
    return (size, unit)


def to_base(size: Decimal, unit: str) -> tuple[Decimal, str] | None:
    """Normalise to base unit: weight→g, volume→ml, count→stuks."""
    if unit == "kg":
        return (size * 1000, "g")
    if unit == "g":
        return (size, "g")
    if unit == "l":
        return (size * 1000, "ml")
    if unit == "cl":
        return (size * 10, "ml")
    if unit == "ml":
        return (size, "ml")
    if unit == "stuks":
        return (size, "stuks")
    return None
