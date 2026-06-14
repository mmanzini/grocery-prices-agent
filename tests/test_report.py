from datetime import date, datetime
from decimal import Decimal

from grocery_agent.models import Item, LineResult, Product, RunResult
from grocery_agent.report import (
    improvement_candidates,
    item_note,
    merge_description,
    skip_note,
    summary_text,
)

TODAY = date(2026, 6, 12)


def _prod(store: str, price: str) -> Product:
    return Product(store=store, store_product_id="x", name=f"{store} thing", price_eur=Decimal(price))


def _line(query: str, prices: dict[str, str | None]) -> LineResult:
    return LineResult(
        item=Item(raw=query, query=query),
        matches={s: (_prod(s, p) if p else None) for s, p in prices.items()},
    )


def test_item_note_cheapest_first():
    line = _line("bananen", {"ah": "4.99", "jumbo": "1.36", "dekamarkt": None})
    note = item_note(line, ["ah", "dekamarkt", "jumbo"], TODAY)
    assert note.startswith("🏷 Jumbo €1.36")
    assert "Deka —" in note
    assert "2026-06-12" in note


def test_item_note_datetime_includes_hour():
    line = _line("bananen", {"ah": "4.99"})
    note = item_note(line, ["ah"], datetime(2026, 6, 12, 18, 9))
    assert note.endswith("| 2026-06-12 18:09")


def test_skip_note():
    item = Item(raw="Ibuprofene", query="Ibuprofene", skip_reason="farmacia")
    assert skip_note(item, TODAY) == "⏭ farmacia | 2026-06-12"


def test_merge_description_preserves_user_text():
    existing = "user wrote this\n🏷 old note | 2026-06-01"
    merged = merge_description(existing, "🏷 new note | 2026-06-12")
    assert merged == "user wrote this\n🏷 new note | 2026-06-12"


def test_merge_description_empty():
    assert merge_description("", "🏷 note") == "🏷 note"


def test_summary_uses_common_totals():
    shops = ["ah", "jumbo"]
    result = RunResult(
        shops=shops,
        lines=[
            _line("a", {"ah": "2.00", "jumbo": "1.00"}),
            _line("b", {"ah": "3.00", "jumbo": None}),  # not common
        ],
    )
    text = summary_text(result, TODAY)
    assert text.startswith("🛒 Cheapest: Jumbo €1.00")
    assert "on 1 comparable items" in text


def test_improvement_candidates():
    def line(raw, aliased, price):
        return LineResult(
            item=Item(raw=raw, query=raw, aliased=aliased),
            matches={"ah": _prod("ah", price) if price else None},
        )

    result = RunResult(
        shops=["ah"],
        lines=[
            line("ok item", True, "1.00"),        # aliased + matched: no candidate
            line("unaliased hit", False, "1.00"), # alias suggestion
            line("unaliased miss", False, None),  # alias_or_exclusion
            line("bad alias", True, None),        # alias_fix
        ],
    )
    kinds = {c["raw"]: c["kind"] for c in improvement_candidates(result)}
    assert kinds == {
        "unaliased hit": "alias",
        "unaliased miss": "alias_or_exclusion",
        "bad alias": "alias_fix",
    }


def test_summary_no_prices():
    result = RunResult(shops=["ah"], lines=[_line("a", {"ah": None})])
    assert summary_text(result, TODAY).startswith("🛒 No prices found")
