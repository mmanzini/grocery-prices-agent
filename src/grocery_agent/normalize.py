from __future__ import annotations

import re

from .config import Config
from .models import Item
from .units import parse_pack


def normalize(items: list[Item], cfg: Config) -> list[Item]:
    """Apply the exclusion list, then the alias map, to every item.

    Excluded items get `skip_reason` set and keep their original query.
    Aliased items get `query` replaced by the alias target (pack hints are
    re-extracted from the alias, falling back to the original hints).
    """
    patterns = [(re.compile(e.match, re.IGNORECASE), e.reason) for e in cfg.exclusions]
    aliases = cfg.aliases()
    out: list[Item] = []
    for item in items:
        updated = item.model_copy()
        for pattern, reason in patterns:
            if pattern.search(item.query) or pattern.search(item.raw):
                updated.skip_reason = reason
                break
        if updated.skip_reason is not None:
            out.append(updated)
            continue
        targets = aliases.get(item.query.strip().lower())
        if not targets:
            out.append(updated)
            continue
        # One list item can map to several concrete products ("cereali" ->
        # two cereal brands); each becomes its own comparison line, all
        # sharing the original raw text and source_id for write-back.
        for target in targets:
            expanded = updated.model_copy()
            expanded.aliased = True
            size, unit = parse_pack(target)
            expanded.query = target
            if size is not None:
                expanded.hint_unit_size = size
                expanded.hint_unit = unit
            out.append(expanded)
    return out
