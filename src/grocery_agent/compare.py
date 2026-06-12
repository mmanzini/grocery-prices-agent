from __future__ import annotations

import asyncio

import httpx

from . import cache
from .matching import best_match
from .models import Item, LineResult, Product, RunResult
from .shops import build_adapters
from .shops.base import ShopAdapter


async def _search_one(
    adapter: ShopAdapter,
    client: httpx.AsyncClient,
    item: Item,
    limit: int,
    ttl_seconds: int,
) -> list[Product]:
    if ttl_seconds > 0:
        cached = cache.get(adapter.store, item.query, limit, ttl=ttl_seconds)
        if cached is not None:
            return [Product.model_validate(p) for p in cached]
    products = await adapter.search(client, item, limit=limit)
    if ttl_seconds > 0:
        cache.put(adapter.store, item.query, limit, [p.model_dump(mode="json") for p in products])
    return products


async def _match_line(
    adapters: list[ShopAdapter],
    client: httpx.AsyncClient,
    item: Item,
    limit: int,
    ttl_seconds: int,
) -> LineResult:
    results = await asyncio.gather(
        *(_search_one(a, client, item, limit, ttl_seconds) for a in adapters),
        return_exceptions=True,
    )
    matches: dict[str, Product | None] = {}
    for adapter, res in zip(adapters, results):
        matches[adapter.store] = None if isinstance(res, Exception) else best_match(item, res)
    return LineResult(item=item, matches=matches)


async def compare(
    items: list[Item],
    shop_keys: list[str],
    limit: int = 15,
    ttl_seconds: int = 6 * 3600,
) -> RunResult:
    """Compare active items across the configured shops. Items with a
    `skip_reason` are carried through in `skipped`, untouched."""
    adapters = build_adapters(shop_keys)
    active = [i for i in items if i.skip_reason is None]
    skipped = [i for i in items if i.skip_reason is not None]
    async with httpx.AsyncClient(http2=False) as client:
        lines = await asyncio.gather(
            *(_match_line(adapters, client, item, limit, ttl_seconds) for item in active)
        )
    return RunResult(shops=shop_keys, lines=list(lines), skipped=skipped)
