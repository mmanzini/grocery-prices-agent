from __future__ import annotations

from typing import Protocol

import httpx

from ..models import Item, Product


class ShopAdapter(Protocol):
    """One supermarket. Implement `search` and register the class in
    `shops/__init__.py:REGISTRY` under a unique `store` key — that key is
    what users put in config.yaml's `shops:` list."""

    store: str
    label: str

    async def search(self, client: httpx.AsyncClient, item: Item, limit: int = 10) -> list[Product]:
        ...
