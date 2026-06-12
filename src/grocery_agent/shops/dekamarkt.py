from __future__ import annotations

from decimal import Decimal

import httpx

from ..models import Item, Product
from ..units import parse_pack

GRAPHQL = "https://web-deka-gateway.dekamarkt.nl/graphql"
# 283 = "Volledig assortiment" — the default "show me everything" store used by www.dekamarkt.nl
# when no store is chosen. Each DekaMarkt branch has its own store ID (listStores to enumerate).
DEFAULT_STORE_ID = 283

SEARCH_QUERY = """query Search($q: String!, $l: Int!) {
  searchProducts(search: $q, limit: $l) {
    products {
      ranking
      product { productId productNumber headerText subText brand packaging image }
    }
  }
}"""

ASSORTMENT_QUERY = """query Assortment($ids: [Int]!, $sid: Int!) {
  productsAssortment(productIds: $ids, storeId: $sid) {
    productId normalPrice offerPrice storeId startDate endDate
  }
}"""


class DekamarktAdapter:
    store = "dekamarkt"
    label = "DekaMarkt"

    def __init__(self, store_id: int = DEFAULT_STORE_ID) -> None:
        self.store_id = store_id

    async def search(self, client: httpx.AsyncClient, item: Item, limit: int = 10) -> list[Product]:
        search_r = await client.post(
            GRAPHQL,
            json={"query": SEARCH_QUERY, "variables": {"q": item.query, "l": limit}},
            headers={"Content-Type": "application/json"},
            timeout=10.0,
        )
        search_r.raise_for_status()
        matches = (
            (search_r.json().get("data") or {})
            .get("searchProducts", {})
            .get("products")
            or []
        )
        if not matches:
            return []

        ids = [m["product"]["productId"] for m in matches]
        ass_r = await client.post(
            GRAPHQL,
            json={"query": ASSORTMENT_QUERY, "variables": {"ids": ids, "sid": self.store_id}},
            headers={"Content-Type": "application/json"},
            timeout=10.0,
        )
        ass_r.raise_for_status()
        ass_list = (ass_r.json().get("data") or {}).get("productsAssortment") or []
        prices: dict[int, dict] = {}
        for a in ass_list:
            if a is not None:
                prices[a["productId"]] = a

        out: list[Product] = []
        for m in matches:
            p = m["product"]
            pid = p["productId"]
            ass = prices.get(pid)
            if not ass:
                continue  # not stocked at this store — can't price it
            offer = ass.get("offerPrice") or 0
            normal = ass.get("normalPrice") or 0
            has_promo = bool(offer) and offer > 0 and offer < normal
            current = Decimal(str(offer)) if has_promo else Decimal(str(normal))
            if current <= 0:
                continue
            size, unit = parse_pack(p.get("packaging") or "")
            out.append(
                Product(
                    store="dekamarkt",
                    store_product_id=str(pid),
                    name=p.get("headerText") or "",
                    brand=p.get("brand") or None,
                    packaging=p.get("packaging"),
                    price_eur=current,
                    price_before_promo_eur=Decimal(str(normal)) if has_promo else None,
                    unit=unit,
                    unit_size=size,
                    url=None,
                )
            )
        return out
