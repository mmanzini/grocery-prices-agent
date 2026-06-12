from __future__ import annotations

import re

from rapidfuzz import fuzz

from .models import Item, Product
from .units import to_base

_TOKEN = re.compile(r"[a-z0-9]+")


def _tokens(s: str) -> set[str]:
    return set(_TOKEN.findall(s.lower()))


def _query_tokens(item: Item) -> set[str]:
    """Query tokens minus the pack-size bit (e.g. '1l', '500g') so we match on the noun."""
    q = item.query.lower()
    q = re.sub(r"\d+(?:[.,]\d+)?\s*(kg|g|ml|cl|l|liter|gram|stuks?|stk|pak)\b", " ", q)
    return set(_TOKEN.findall(q))


def score(item: Item, product: Product, base_rank: int = 0) -> float:
    """Score a candidate product against a basket item. Higher is better.

    `base_rank` is the 0-based index from the upstream search engine — earlier = more relevant.
    We trust the store's search a fair amount and only rerank gently from there.
    """
    q_tokens = _query_tokens(item)
    # Concatenated query (for Dutch fused words, e.g. "kip filet" -> "kipfilet").
    q_contig = "".join(q_tokens)
    name_lower = product.name.lower()
    name_tokens = _tokens(product.name)

    base = fuzz.token_set_ratio(" ".join(q_tokens), name_lower)

    # Accept a query token as "present" if it appears anywhere in the name (handles Dutch
    # fused words: "kip" is present in "kipfilet", "brood" in "naanbrood").
    def _present(tok: str) -> bool:
        return len(tok) >= 3 and tok in name_lower

    missing = [t for t in q_tokens if not _present(t)]
    # Forgive one missing token for multi-word queries (e.g. "kip filet" matches "kipfilet"
    # if `_present` already caught one of them — this handles the other direction too).
    if len(q_tokens) > 1 and len(missing) == len(q_tokens) and q_contig in name_lower.replace(" ", ""):
        missing = []
    if missing:
        # Softer penalty than before — store search engines already did relevance filtering.
        base -= 15 * len(missing)

    # Trust the store's search ordering: small bonus for earlier results.
    base += max(0, 10 - base_rank)

    # Prefer matching pack unit/size when the user gave one.
    if item.hint_unit and item.hint_unit_size and product.unit and product.unit_size:
        q_base = to_base(item.hint_unit_size, item.hint_unit)
        p_base = to_base(product.unit_size, product.unit)
        if q_base and p_base and q_base[1] == p_base[1]:
            ratio = float(min(q_base[0], p_base[0])) / float(max(q_base[0], p_base[0]))
            base += 15 * ratio
        elif q_base and p_base:
            base -= 10

    # Very long names are more likely bundles / odd variants than a direct match.
    n_words = len(name_tokens)
    if n_words > 8:
        base -= (n_words - 8) * 1.5

    return float(base)


MIN_ACCEPT_SCORE = 25.0


def best_match(item: Item, candidates: list[Product]) -> Product | None:
    if not candidates:
        return None
    scored = [(score(item, p, rank), p) for rank, p in enumerate(candidates)]
    scored.sort(key=lambda sp: sp[0], reverse=True)
    top_score, top = scored[0]
    if top_score < MIN_ACCEPT_SCORE:
        return None
    return top
