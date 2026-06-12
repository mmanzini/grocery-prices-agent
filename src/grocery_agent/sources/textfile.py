from __future__ import annotations

from pathlib import Path

from ..models import Item
from ..parse import parse_line


class TextfileSource:
    """Plain-text basket: one item per line, '#' for comments. Suggestions
    are written to a sibling report file (`<basket>.report.txt`) — the
    basket itself is never modified."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.report_path = self.path.with_suffix(self.path.suffix + ".report.txt")
        self._notes: list[str] = []

    def read_items(self) -> list[Item]:
        out: list[Item] = []
        for n, raw in enumerate(self.path.read_text(encoding="utf-8").splitlines()):
            item = parse_line(raw, source_id=str(n))
            if item is not None:
                out.append(item)
        return out

    def write_item_note(self, item: Item, note: str) -> None:
        self._notes.append(f"{item.raw}\n  {note}")

    def write_summary(self, text: str) -> None:
        body = "\n\n".join([text, *self._notes]) + "\n"
        self.report_path.write_text(body, encoding="utf-8")
