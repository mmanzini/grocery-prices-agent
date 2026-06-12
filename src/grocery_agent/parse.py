from __future__ import annotations

import re

from .models import Item
from .units import parse_pack

_QTY_PREFIX = re.compile(r"^\s*(\d+)\s*[x×]\s*", re.IGNORECASE)


def parse_line(raw: str, source_id: str | None = None) -> Item | None:
    """Turn one list line ('2x melk 1L') into an Item. Returns None for
    blank lines and '#' comments."""
    line = raw.strip()
    if not line or line.startswith("#"):
        return None
    qty = 1
    m = _QTY_PREFIX.match(line)
    if m:
        qty = int(m.group(1))
        line = line[m.end():].strip()
    size, unit = parse_pack(line)
    return Item(
        raw=raw.strip(),
        query=line,
        quantity=qty,
        hint_unit=unit,
        hint_unit_size=size,
        source_id=source_id,
    )
