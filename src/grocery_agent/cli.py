from __future__ import annotations

import asyncio
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import typer

from . import cache as cache_mod
from . import report
from .compare import compare
from .config import Config, load_config
from .models import RunResult
from .normalize import normalize
from .parse import parse_line
from .sources import build_source

app = typer.Typer(
    add_completion=False,
    help="Scan a grocery list, compare prices across shops, and write a where-to-buy suggestion back.",
)

COL_ITEM = 32
COL_STORE = 20


def _fmt_price(p: Decimal | None) -> str:
    return f"€{p:.2f}" if p is not None else "—"


def _print_table(result: RunResult) -> None:
    shops = result.shops
    header = f"{'Item':<{COL_ITEM}}" + "".join(
        f"{report.LABELS.get(s, s):<{COL_STORE}}" for s in shops
    )
    print(header)
    print("-" * len(header))
    for line in result.lines:
        label = line.item.raw
        if line.item.quantity != 1 and not label.lower().startswith(f"{line.item.quantity}x"):
            label = f"{line.item.quantity}× {label}"
        row = f"{label[:COL_ITEM-1]:<{COL_ITEM}}"
        for store in shops:
            prod = line.matches[store]
            if prod is None:
                cell = "—"
            else:
                unit = prod.price_eur * line.item.quantity
                tag = " ★" if prod.on_promo else ""
                cell = f"{_fmt_price(unit)}{tag}"
            row += f"{cell:<{COL_STORE}}"
        print(row)

    print("-" * len(header))
    totals = result.totals()
    coverage = result.coverage()
    n = len(result.lines)
    winner = result.cheapest()
    row = f"{'TOTAL':<{COL_ITEM}}"
    for s in shops:
        mark = "  (cheapest)" if s == winner else ""
        row += f"{_fmt_price(totals[s]) + mark:<{COL_STORE}}"
    print(row)
    row = f"{'coverage':<{COL_ITEM}}"
    for s in shops:
        row += f"{f'{coverage[s]}/{n}':<{COL_STORE}}"
    print(row)

    if result.skipped:
        print()
        print("Skipped:")
        for item in result.skipped:
            print(f"  {item.raw!r}  ({item.skip_reason})")

    candidates = report.improvement_candidates(result)
    if candidates:
        print()
        print("Improve (alias/exclusion candidates):")
        for c in candidates:
            print(f"  {c['raw']!r}  [{c['kind']}]  {c['reason']}")

    print()
    print("Matches:")
    for line in result.lines:
        print(f"  {line.item.raw!r}  →  {line.item.query!r}")
        for s in shops:
            prod = line.matches[s]
            lab = report.LABELS.get(s, s)
            if prod is None:
                print(f"    {lab:<9}  (no match)")
            else:
                extras = []
                if prod.packaging:
                    extras.append(prod.packaging)
                if prod.on_promo and prod.price_before_promo_eur:
                    extras.append(f"was €{prod.price_before_promo_eur:.2f}")
                tail = f"  [{', '.join(extras)}]" if extras else ""
                print(f"    {lab:<9}  €{prod.price_eur:.2f}  {prod.name}{tail}")


def _run_pipeline(cfg: Config, limit: int, no_cache: bool) -> tuple[RunResult, object]:
    source = build_source(cfg)
    items = source.read_items()
    if not items:
        typer.echo("List is empty — nothing to compare.")
        raise typer.Exit(code=1)
    items = normalize(items, cfg)
    ttl = 0 if no_cache else cfg.cache_ttl_hours * 3600
    result = asyncio.run(compare(items, cfg.shops, limit=limit, ttl_seconds=ttl))
    return result, source


def _emit(result: RunResult, as_json: bool) -> None:
    if as_json:
        payload = result.model_dump(mode="json")
        payload["totals"] = {s: str(t) for s, t in result.totals().items()}
        common, n_common = result.common_totals()
        payload["common_totals"] = {s: str(t) for s, t in common.items()}
        payload["common_lines"] = n_common
        payload["coverage"] = result.coverage()
        payload["cheapest"] = result.cheapest()
        payload["improvement_candidates"] = report.improvement_candidates(result)
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        _print_table(result)


@app.command(name="compare")
def compare_cmd(
    config: Path = typer.Option(None, "--config", "-c", help="Path to config.yaml."),
    limit: int = typer.Option(15, help="Candidates per shop per query."),
    no_cache: bool = typer.Option(False, "--no-cache", help="Bypass the local price cache."),
    as_json: bool = typer.Option(False, "--json", help="Machine-readable output."),
) -> None:
    """Dry run: read the list and compare prices. Writes nothing back."""
    cfg = load_config(config)
    result, _ = _run_pipeline(cfg, limit, no_cache)
    _emit(result, as_json)


@app.command()
def run(
    config: Path = typer.Option(None, "--config", "-c", help="Path to config.yaml."),
    limit: int = typer.Option(15, help="Candidates per shop per query."),
    no_cache: bool = typer.Option(False, "--no-cache", help="Bypass the local price cache."),
    as_json: bool = typer.Option(False, "--json", help="Machine-readable output."),
) -> None:
    """Compare prices AND write suggestions back to the list."""
    cfg = load_config(config)
    result, source = _run_pipeline(cfg, limit, no_cache)
    now = datetime.now()
    # One list item can expand into several lines (multi-product alias);
    # group them so each source item gets a single note with one 🏷 line
    # per product.
    grouped: dict[str, list] = {}
    for line in result.lines:
        key = line.item.source_id or line.item.raw
        grouped.setdefault(key, []).append(line)
    for lines in grouped.values():
        note = "\n".join(report.item_note(ln, result.shops, now) for ln in lines)
        source.write_item_note(lines[0].item, note)
    for item in result.skipped:
        source.write_item_note(item, report.skip_note(item, now))
    source.write_summary(report.summary_text(result, now))
    _emit(result, as_json)
    if not as_json:
        print()
        print(f"Wrote {len(grouped)} suggestions + {len(result.skipped)} skip notes + summary.")


@app.command()
def lookup(
    query: str = typer.Argument(..., help="Single query, e.g. '2x melk 1L'."),
    config: Path = typer.Option(None, "--config", "-c"),
    limit: int = typer.Option(15),
    no_cache: bool = typer.Option(False, "--no-cache"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """One-off price lookup for a single item (no list, no write-back)."""
    cfg = load_config(config)
    item = parse_line(query)
    if item is None:
        typer.echo("Empty query.")
        raise typer.Exit(code=1)
    items = normalize([item], cfg)
    ttl = 0 if no_cache else cfg.cache_ttl_hours * 3600
    result = asyncio.run(compare(items, cfg.shops, limit=limit, ttl_seconds=ttl))
    _emit(result, as_json)


@app.command(name="cache")
def cache_cmd(clear: bool = typer.Option(False, "--clear", help="Clear the on-disk price cache.")) -> None:
    if clear:
        cache_mod.clear()
        typer.echo("Cache cleared.")
    else:
        typer.echo(f"Cache DB: {cache_mod.CACHE_PATH}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
