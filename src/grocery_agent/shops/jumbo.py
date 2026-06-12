from __future__ import annotations

from decimal import Decimal

import httpx

from ..models import Item, Product
from ..units import parse_pack

# The jumbo.com website GraphQL gateway. The legacy mobile API
# (mobileapi.jumbo.com/v17) is behind Akamai and rejects non-app TLS
# clients, but the web gateway answers anonymously as long as the Apollo
# client headers are present — without them it returns
# 401 {"errors":[{"message":"No client headers set"}]}.
# Introspection is disabled; the query below was derived from validation
# error messages (verified live 2026-06-12). Prices are in euro cents.
GRAPHQL = "https://www.jumbo.com/api/graphql"

HEADERS = {
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
    "apollographql-client-name": "basket-web",
    "apollographql-client-version": "1.0.0",
}

SEARCH_QUERY = """query Search($q: String!) {
  searchProducts(input: { searchTerms: $q, searchType: "keyword", offSet: 0 }) {
    products {
      id
      title
      brand
      link
      availability { isAvailable }
      price { price promoPrice pricePerUnit { price unit } }
    }
  }
}"""


class JumboAdapter:
    store = "jumbo"
    label = "Jumbo"

    async def search(self, client: httpx.AsyncClient, item: Item, limit: int = 10) -> list[Product]:
        q = item.query.strip()
        if not q:
            return []
        r = await client.post(
            GRAPHQL,
            json={"query": SEARCH_QUERY, "variables": {"q": q}},
            headers=HEADERS,
            timeout=10.0,
        )
        r.raise_for_status()
        products = (
            (r.json().get("data") or {}).get("searchProducts", {}).get("products") or []
        )
        out: list[Product] = []
        for p in products[:limit]:
            price_block = p.get("price") or {}
            cents = price_block.get("price")
            if cents in (None, 0):
                continue
            availability = p.get("availability") or {}
            if availability.get("isAvailable") is False:
                continue
            promo_cents = price_block.get("promoPrice")
            has_promo = promo_cents is not None and promo_cents < cents
            price = Decimal(promo_cents if has_promo else cents) / 100
            ppu_block = price_block.get("pricePerUnit") or {}
            ppu = (
                Decimal(ppu_block["price"]) / 100
                if ppu_block.get("price") not in (None, 0)
                else None
            )
            # No packaging field on this type — pack size lives in the title
            # ("Jumbo Verse Halfvolle Melk 1 L").
            size, unit = parse_pack(p.get("title") or "")
            link = p.get("link")
            out.append(
                Product(
                    store="jumbo",
                    store_product_id=str(p.get("id") or ""),
                    name=p.get("title") or "",
                    brand=p.get("brand") or None,
                    packaging=None,
                    price_eur=price,
                    price_before_promo_eur=Decimal(cents) / 100 if has_promo else None,
                    unit=unit,
                    unit_size=size,
                    price_per_unit_eur=ppu,
                    url=f"https://www.jumbo.com{link}" if link else None,
                )
            )
        return out
