from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from pydantic import BaseModel, Field


class Product(BaseModel):
    store: str
    store_product_id: str
    name: str
    brand: str | None = None
    packaging: str | None = None
    price_eur: Decimal
    price_before_promo_eur: Decimal | None = None
    unit: str | None = None
    unit_size: Decimal | None = None
    price_per_unit_eur: Decimal | None = None
    url: str | None = None
    fetched_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def on_promo(self) -> bool:
        return (
            self.price_before_promo_eur is not None
            and self.price_before_promo_eur > self.price_eur
        )


class Item(BaseModel):
    raw: str
    query: str
    quantity: int = 1
    hint_unit: str | None = None
    hint_unit_size: Decimal | None = None
    source_id: str | None = None
    skip_reason: str | None = None
    aliased: bool = False


class LineResult(BaseModel):
    item: Item
    matches: dict[str, Product | None]


class RunResult(BaseModel):
    shops: list[str]
    lines: list[LineResult]
    skipped: list[Item] = Field(default_factory=list)

    def totals(self) -> dict[str, Decimal]:
        out: dict[str, Decimal] = {s: Decimal(0) for s in self.shops}
        for line in self.lines:
            for store, prod in line.matches.items():
                if prod is not None:
                    out[store] += prod.price_eur * line.item.quantity
        return out

    def common_totals(self) -> tuple[dict[str, Decimal], int]:
        """Totals over only the lines every shop matched — the honest
        single-shop comparison. Returns (totals, n_common_lines)."""
        common = [
            line
            for line in self.lines
            if all(line.matches.get(s) is not None for s in self.shops)
        ]
        out: dict[str, Decimal] = {s: Decimal(0) for s in self.shops}
        for line in common:
            for store in self.shops:
                prod = line.matches[store]
                assert prod is not None
                out[store] += prod.price_eur * line.item.quantity
        return out, len(common)

    def coverage(self) -> dict[str, int]:
        out: dict[str, int] = {s: 0 for s in self.shops}
        for line in self.lines:
            for store, prod in line.matches.items():
                if prod is not None:
                    out[store] += 1
        return out

    def cheapest(self) -> str | None:
        """Cheapest shop on common-coverage totals; falls back to full
        totals when no line is matched by every shop."""
        totals, n = self.common_totals()
        if n == 0:
            totals = self.totals()
        priced = {s: t for s, t in totals.items() if t > 0}
        if not priced:
            return None
        return min(priced, key=lambda s: priced[s])
