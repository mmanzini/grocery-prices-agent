from decimal import Decimal

from grocery_agent.matching import best_match
from grocery_agent.models import Item, Product


def _item(query: str, **kw) -> Item:
    return Item(raw=query, query=query, **kw)


def _prod(name: str, price: str = "2.00", unit: str | None = None, size: str | None = None) -> Product:
    return Product(
        store="ah",
        store_product_id="x",
        name=name,
        price_eur=Decimal(price),
        unit=unit,
        unit_size=Decimal(size) if size else None,
    )


def test_skips_unrelated_first_result():
    item = _item("melk")
    candidates = [
        _prod("Chocoladebonbons"),  # no "melk"
        _prod("Halfvolle melk"),
    ]
    best = best_match(item, candidates)
    assert best is not None
    assert best.name == "Halfvolle melk"


def test_fused_word_match():
    item = _item("kip filet")
    candidates = [
        _prod("AH Scharrel kipfilet"),
        _prod("Iets anders"),
    ]
    best = best_match(item, candidates)
    assert best is not None
    assert "kipfilet" in best.name.lower()


def test_size_hint_prefers_matching_pack():
    item = _item("melk 1L", hint_unit="l", hint_unit_size=Decimal("1"))
    candidates = [
        _prod("Halfvolle melk 1L", unit="l", size="1"),
        _prod("Halfvolle melk 2L", unit="l", size="2"),
    ]
    best = best_match(item, candidates)
    assert best is not None
    assert "1L" in best.name


def test_no_candidates():
    assert best_match(_item("melk"), []) is None


def test_rejects_unrelated():
    item = _item("melk")
    cands = [_prod("Tilda Chili naanbrood")]
    assert best_match(item, cands) is None
