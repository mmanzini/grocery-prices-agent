from __future__ import annotations

from typing import Protocol

from ..models import Item


class ListSource(Protocol):
    """A grocery-list backend. Implement these three methods and register
    the class in `sources/__init__.py:REGISTRY` to plug in a new source
    (Notion, Google Tasks, a shared note, ...)."""

    def read_items(self) -> list[Item]:
        """Return the open list items (already parsed into Items)."""
        ...

    def write_item_note(self, item: Item, note: str) -> None:
        """Attach/update the suggestion note on one item. Must be
        idempotent: replace the previous agent note, preserve user text."""
        ...

    def write_summary(self, text: str) -> None:
        """Create/update the single whole-list summary entry."""
        ...
