from pathlib import Path

from grocery_agent.config import Config, Exclusion
from grocery_agent.normalize import normalize
from grocery_agent.parse import parse_line


def _cfg(tmp_path: Path, aliases: str = "", exclusions: list[Exclusion] | None = None) -> Config:
    aliases_path = tmp_path / "aliases.yaml"
    aliases_path.write_text(aliases, encoding="utf-8")
    cfg = Config(exclusions=exclusions or [], aliases_file=str(aliases_path))
    cfg.base_dir = tmp_path
    return cfg


def test_exclusion_sets_skip_reason(tmp_path):
    cfg = _cfg(tmp_path, exclusions=[Exclusion(match="ibuprofene", reason="farmacia")])
    items = [parse_line("Ibuprofene 6 anni")]
    out = normalize(items, cfg)
    assert out[0].skip_reason == "farmacia"


def test_exclusion_exact_vague(tmp_path):
    cfg = _cfg(tmp_path, exclusions=[Exclusion(match="^frutta$", reason="troppo generico")])
    out = normalize([parse_line("frutta"), parse_line("frutta secca")], cfg)
    assert out[0].skip_reason == "troppo generico"
    assert out[1].skip_reason is None  # anchored regex must not catch supersets


def test_alias_replaces_query_case_insensitive(tmp_path):
    cfg = _cfg(tmp_path, aliases="banane: bananen\nlatte: halfvolle melk\n")
    out = normalize([parse_line("Banane"), parse_line("LATTE")], cfg)
    assert out[0].query == "bananen"
    assert out[1].query == "halfvolle melk"
    assert out[0].raw == "Banane"  # original preserved for write-back


def test_alias_pack_hint_extracted(tmp_path):
    cfg = _cfg(tmp_path, aliases="latte: halfvolle melk 1L\n")
    out = normalize([parse_line("latte")], cfg)
    assert out[0].hint_unit == "l"


def test_alias_list_expands_to_multiple_lines(tmp_path):
    cfg = _cfg(
        tmp_path,
        aliases="cereali:\n  - kellogg's coco pops\n  - kellogg's honey loops\n",
    )
    out = normalize([parse_line("Cereali", source_id="t1")], cfg)
    assert [i.query for i in out] == ["kellogg's coco pops", "kellogg's honey loops"]
    assert all(i.raw == "Cereali" for i in out)
    assert all(i.source_id == "t1" for i in out)  # write-back groups on this


def test_unaliased_passthrough(tmp_path):
    cfg = _cfg(tmp_path)
    out = normalize([parse_line("philadelphia")], cfg)
    assert out[0].query == "philadelphia"
    assert out[0].skip_reason is None
