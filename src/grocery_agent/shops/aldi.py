from __future__ import annotations

from decimal import Decimal
from urllib.parse import quote

import httpx

from ..models import Item, Product
from ..units import parse_pack

# NOTE (2026-06-12): this endpoint still answers HTTP 200 but returns an
# empty `articles` array for every query — Aldi NL appears to have emptied
# the catalogue behind it. The adapter is kept because it degrades
# gracefully (no match) and may come back; it is disabled in the default
# config. See README.
BASE = "https://webservice.aldi.nl/api/v1"


class AldiAdapter:
    store = "aldi"
    label = "Aldi"

    async def search(self, client: httpx.AsyncClient, item: Item, limit: int = 10) -> list[Product]:
        q = item.query.strip()
        if not q:
            return []
        r = await client.get(
            f"{BASE}/articlesearch/{quote(q, safe='')}.json",
            headers={
                "User-Agent": "grocery-prices-agent/0.1",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            timeout=10.0,
        )
        r.raise_for_status()
        payload = r.json()
        out: list[Product] = []
        for a in (payload.get("articles") or [])[:limit]:
            price_raw = a.get("price")
            if price_raw in (None, "", "0", "0.00"):
                continue
            try:
                price = Decimal(str(price_raw))
            except Exception:
                continue
            if a.get("isSoldOut") is True or a.get("isNotAvailable") is True:
                continue
            old_raw = a.get("oldPrice")
            old_price = None
            try:
                if old_raw not in (None, ""):
                    op = Decimal(str(old_raw))
                    if op > price:
                        old_price = op
            except Exception:
                pass

            size, unit = parse_pack((a.get("salesUnit") or "").replace("-", ""))
            ppu = None
            try:
                bpv = a.get("basePriceValue")
                if bpv not in (None, "", 0):
                    ppu = Decimal(str(bpv))
            except Exception:
                ppu = None

            url = a.get("webDetailURL")
            if url and not url.startswith("http"):
                url = "https://www.aldi.nl" + (url if url.startswith("/") else "/" + url)

            out.append(
                Product(
                    store="aldi",
                    store_product_id=str(a.get("articleNumber") or a.get("articleId") or ""),
                    name=a.get("title") or "",
                    brand=(a.get("brandName") or None),
                    packaging=a.get("salesUnit"),
                    price_eur=price,
                    price_before_promo_eur=old_price,
                    unit=unit,
                    unit_size=size,
                    price_per_unit_eur=ppu,
                    url=url,
                )
            )
        return out
