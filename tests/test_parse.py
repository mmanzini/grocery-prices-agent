from decimal import Decimal

from grocery_agent.parse import parse_line


def test_plain_item():
    item = parse_line("melk 1L")
    assert item is not None
    assert item.query == "melk 1L"
    assert item.quantity == 1
    assert item.hint_unit == "l"
    assert item.hint_unit_size == Decimal("1")


def test_quantity_prefix():
    item = parse_line("2x melk 1L")
    assert item is not None
    assert item.quantity == 2
    assert item.query == "melk 1L"
    assert item.raw == "2x melk 1L"


def test_comment_and_blank():
    assert parse_line("# a comment") is None
    assert parse_line("   ") is None


def test_source_id_carried():
    item = parse_line("melk", source_id="task-123")
    assert item is not None
    assert item.source_id == "task-123"


def test_unit_variants():
    for raw, size, unit in [
        ("kaas 500g", Decimal("500"), "g"),
        ("yoghurt 2kg", Decimal("2"), "kg"),
        ("cola 1,5l", Decimal("1.5"), "l"),
        ("eieren 10 stuks", Decimal("10"), "stuks"),
    ]:
        item = parse_line(raw)
        assert item is not None
        assert item.hint_unit_size == size
        assert item.hint_unit == unit
