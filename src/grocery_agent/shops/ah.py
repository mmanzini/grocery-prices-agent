from __future__ import annotations

import re
import time
from decimal import Decimal

import httpx

from ..models import Item, Product
from ..units import parse_pack

BASE = "https://api.ah.nl"
UA = "Appie/8.22.3"
APP_HEADER = "AHWEBSHOP"

_token_cache: dict[str, object] = {"token": None, "exp": 0.0}


async def _token(client: httpx.AsyncClient) -> str:
    now = time.time()
    tok = _token_cache.get("token")
    if isinstance(tok, str) and float(_token_cache.get("exp", 0)) > now + 60:
        return tok
    r = await client.post(
        f"{BASE}/mobile-auth/v1/auth/token/anonymous",
        json={"clientId": "appie"},
        headers={"User-Agent": UA, "Content-Type": "application/json"},
        timeout=10.0,
    )
    r.raise_for_status()
    data = r.json()
    _token_cache["token"] = data["access_token"]
    _token_cache["exp"] = now + int(data.get("expires_in", 600))
    return data["access_token"]


class AHAdapter:
    store = "ah"
    label = "AH"

    async def search(self, client: httpx.AsyncClient, item: Item, limit: int = 10) -> list[Product]:
        token = await _token(client)
        r = await client.get(
            f"{BASE}/mobile-services/product/search/v2",
            params={"query": item.query, "size": str(limit)},
            headers={
                "Authorization": f"Bearer {token}",
                "User-Agent": UA,
                "X-Application": APP_HEADER,
                "Accept": "application/json",
            },
            timeout=10.0,
        )
        r.raise_for_status()
        payload = r.json()
        out: list[Product] = []
        for p in payload.get("products", []):
            # AH sets currentPrice only when a promo is active; regular-price items have it None.
            # Fall back to priceBeforeBonus (the sticker price) when that happens.
            promo_price = p.get("currentPrice")
            regular = p.get("priceBeforeBonus")
            if promo_price is None and regular is None:
                continue
            has_promo = promo_price is not None and regular is not None and promo_price < regular
            price = promo_price if promo_price is not None else regular
            size, unit = parse_pack(p.get("salesUnitSize") or "")
            ppu = _parse_price_per_unit(p.get("unitPriceDescription"))
            out.append(
                Product(
                    store="ah",
                    store_product_id=str(p.get("webshopId") or p.get("hqId") or ""),
                    name=p.get("title") or "",
                    brand=p.get("brand"),
                    packaging=p.get("salesUnitSize"),
                    price_eur=Decimal(str(price)),
                    price_before_promo_eur=_opt_dec(regular) if has_promo else None,
                    unit=unit,
                    unit_size=size,
                    price_per_unit_eur=ppu,
                    url=f"https://www.ah.nl/producten/product/wi{p.get('webshopId')}"
                    if p.get("webshopId")
                    else None,
                )
            )
        return out


def _opt_dec(x: object) -> Decimal | None:
    if x is None:
        return None
    try:
        return Decimal(str(x))
    except Exception:
        return None


def _parse_price_per_unit(desc: str | None) -> Decimal | None:
    # "prijs per liter €1.99"
    if not desc:
        return None
    m = re.search(r"€\s*([0-9]+(?:[.,][0-9]+)?)", desc)
    if not m:
        return None
    return Decimal(m.group(1).replace(",", "."))
