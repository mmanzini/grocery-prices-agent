from __future__ import annotations

from datetime import date
from decimal import Decimal

from .models import Item, LineResult, RunResult

# Markers identify agent-written content so write-backs stay idempotent:
# sources replace only lines starting with these, never user text.
ITEM_MARKER = "🏷"
SKIP_MARKER = "⏭"
SUMMARY_MARKER = "🛒"
ALL_MARKERS = (ITEM_MARKER, SKIP_MARKER, SUMMARY_MARKER)

LABELS = {"ah": "AH", "dekamarkt": "Deka", "aldi": "Aldi", "jumbo": "Jumbo"}


def _label(store: str) -> str:
    return LABELS.get(store, store)


def _fmt(p: Decimal | None) -> str:
    return f"€{p:.2f}" if p is not None else "—"


def item_note(line: LineResult, shops: list[str], today: date) -> str:
    """One-line per-item suggestion, cheapest shop first."""
    priced = [(s, line.matches[s]) for s in shops]
    priced.sort(key=lambda sp: (sp[1] is None, sp[1].price_eur if sp[1] else 0))
    parts = []
    for store, prod in priced:
        if prod is None:
            parts.append(f"{_label(store)} —")
        else:
            promo = "★" if prod.on_promo else ""
            parts.append(f"{_label(store)} €{prod.price_eur:.2f}{promo}")
    return f"{ITEM_MARKER} {' · '.join(parts)} | q: {line.item.query} | {today.isoformat()}"


def skip_note(item: Item, today: date) -> str:
    return f"{SKIP_MARKER} {item.skip_reason} | {today.isoformat()}"


def summary_text(result: RunResult, today: date) -> str:
    cheapest = result.cheapest()
    if cheapest is None:
        return f"{SUMMARY_MARKER} No prices found | {today.isoformat()}"
    common, n_common = result.common_totals()
    totals = common if n_common > 0 else result.totals()
    n_basis = n_common if n_common > 0 else len(result.lines)
    ordered = sorted(
        ((s, t) for s, t in totals.items() if t > 0), key=lambda st: st[1]
    )
    winner_s, winner_t = ordered[0]
    rest = " · ".join(f"{_label(s)} €{t:.2f}" for s, t in ordered[1:])
    coverage = result.coverage()
    cov = ", ".join(f"{_label(s)} {coverage[s]}/{len(result.lines)}" for s in result.shops)
    tail = f" ({rest})" if rest else ""
    return (
        f"{SUMMARY_MARKER} Cheapest: {_label(winner_s)} €{winner_t:.2f}{tail} "
        f"on {n_basis} comparable items | coverage: {cov} | {today.isoformat()}"
    )


def merge_description(existing: str, note: str) -> str:
    """Replace any previous agent-written marker lines in a description,
    preserving everything the user wrote."""
    kept = [
        ln
        for ln in (existing or "").splitlines()
        if not ln.strip().startswith(ALL_MARKERS)
    ]
    kept = [ln for ln in kept if ln.strip()]
    return "\n".join([*kept, note]) if kept else note
