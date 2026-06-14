from __future__ import annotations

from datetime import date, datetime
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


def _stamp(ts: date | datetime) -> str:
    """Date tag for notes — includes the hour when a datetime is given."""
    if isinstance(ts, datetime):
        return ts.strftime("%Y-%m-%d %H:%M")
    return ts.isoformat()


def item_note(line: LineResult, shops: list[str], ts: date | datetime) -> str:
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
    return f"{ITEM_MARKER} {' · '.join(parts)} | q: {line.item.query} | {_stamp(ts)}"


def skip_note(item: Item, ts: date | datetime) -> str:
    return f"{SKIP_MARKER} {item.skip_reason} | {_stamp(ts)}"


def summary_text(result: RunResult, ts: date | datetime) -> str:
    cheapest = result.cheapest()
    if cheapest is None:
        return f"{SUMMARY_MARKER} No prices found | {_stamp(ts)}"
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
        f"on {n_basis} comparable items | coverage: {cov} | {_stamp(ts)}"
    )


def improvement_candidates(result: RunResult) -> list[dict]:
    """Deterministic signals that the alias or exclusion tables could be
    improved. The CLI prints these after every run; the skill / scheduled
    agent turns them into concrete proposals."""
    out: list[dict] = []
    for line in result.lines:
        n_matched = sum(1 for p in line.matches.values() if p is not None)
        if not line.item.aliased and n_matched == 0:
            out.append(
                {
                    "raw": line.item.raw,
                    "query": line.item.query,
                    "kind": "alias_or_exclusion",
                    "reason": "no alias and no shop matched — add an alias with a "
                    "catalogue search term, or an exclusion if it doesn't belong "
                    "in the scan",
                }
            )
        elif not line.item.aliased:
            out.append(
                {
                    "raw": line.item.raw,
                    "query": line.item.query,
                    "kind": "alias",
                    "reason": "matched on the raw text without an alias — add one "
                    "to make matching deterministic",
                }
            )
        elif n_matched == 0:
            out.append(
                {
                    "raw": line.item.raw,
                    "query": line.item.query,
                    "kind": "alias_fix",
                    "reason": "alias matched nothing in any shop — the search term "
                    "may need rewording",
                }
            )
    return out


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
