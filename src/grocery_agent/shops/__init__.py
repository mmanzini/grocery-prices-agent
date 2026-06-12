from __future__ import annotations

from .ah import AHAdapter
from .aldi import AldiAdapter
from .base import ShopAdapter
from .dekamarkt import DekamarktAdapter
from .jumbo import JumboAdapter

# To add a shop: drop an adapter module in this package and register it here.
# The key is what users put in config.yaml's `shops:` list.
REGISTRY: dict[str, type] = {
    AHAdapter.store: AHAdapter,
    DekamarktAdapter.store: DekamarktAdapter,
    AldiAdapter.store: AldiAdapter,
    JumboAdapter.store: JumboAdapter,
}


def build_adapters(shop_keys: list[str]) -> list[ShopAdapter]:
    unknown = [k for k in shop_keys if k not in REGISTRY]
    if unknown:
        raise KeyError(
            f"Unknown shop(s) in config: {', '.join(unknown)}. "
            f"Available: {', '.join(sorted(REGISTRY))}"
        )
    return [REGISTRY[k]() for k in shop_keys]
