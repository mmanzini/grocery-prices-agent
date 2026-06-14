---
name: grocery-prices
description: Scan the grocery list, compare prices across supermarkets, and write where-to-buy suggestions back to the list. Trigger on "/grocery-prices", "check grocery prices", "where should I buy my groceries", "dove conviene comprare", "controlla i prezzi della spesa", or any request to compare supermarket prices for the shopping list.
---

# Grocery prices

Run the grocery-prices-agent pipeline, resolve items the alias map doesn't
cover, sanity-check matches, and write suggestions back to the list.

The project root is the directory containing this plugin (it has
`pyproject.toml`, `config.yaml`, `aliases.yaml`). All commands run from
there with `.venv/bin/grocery-prices-agent` (create the venv with
`python3.12 -m venv .venv && .venv/bin/pip install -e .` if missing).

## Steps

1. **Dry run.** `.venv/bin/grocery-prices-agent compare --json`. If it
   fails on a missing Todoist token, tell the user to put
   `TODOIST_API_TOKEN=...` in a `.env` file next to `config.yaml`
   (Todoist → Settings → Integrations → Developer) and stop.

2. **Resolve unmatched items.** For every line in the JSON where the
   item's `query` equals its `raw` (no alias fired) AND most shops
   returned no match, the alias map is missing an entry. Translate the
   item from the list language to the shop-catalogue language
   (`language` in config.yaml), preferring the generic supermarket
   term over a literal translation (e.g. Italian "cotto" → Dutch
   "gekookte ham", not "gekookt"). Append the new entries to
   `aliases.yaml` (lowercase key, one line each, keep the file sorted
   loosely by theme). When the user describes multiple products in one
   item ("cereali cioccolato ed anelli" = a chocolate cereal AND a
   honey-loops cereal), use the YAML list form — one query per concrete
   product; ask the user which brands they mean if unclear. Items that
   are genuinely too vague to shop for
   (e.g. "frutta", "stuff for dinner") should instead be proposed to
   the user as additions to `exclusions` in config.yaml — do not
   invent a guess query for them.

3. **Re-run** `compare --json` if step 2 added aliases.

4. **Sanity-check matches.** Scan each line's matched product names
   against the item's intent. Known failure mode: fuzzy matching picks
   a themed product instead of the real thing ("banaan" → banana-
   flavoured sweets, "kaas" → cheese crackers). For any bogus match,
   re-run that single item with
   `.venv/bin/grocery-prices-agent lookup "<query>" --json` using a more
   specific query and update `aliases.yaml` if the better query works.
   If nothing works, leave it — a no-match is better than a wrong price.

5. **Write back.** `.venv/bin/grocery-prices-agent run --json`. This
   updates each list item's note (only the agent's own 🏷/⏭ marker
   lines are replaced; user text is preserved) and the 🛒 summary entry.

6. **Suggest improvements.** Read `improvement_candidates` from the run's
   JSON output (also printed as the "Improve:" block in table mode) and
   turn each into a concrete proposal:
   - `alias` / `alias_or_exclusion` → propose the exact `aliases.yaml`
     line(s) (translated, generic catalogue term; list form for
     multi-product items). Apply alias additions directly per step 2.
   - `alias_fix` → propose a reworded search term; verify it first with
     `lookup "<term>" --json` before changing the alias.
   - Items that look like things the user never buys at a supermarket,
     or recurring too-vague entries → propose an `exclusions` entry for
     config.yaml with a one-line reason. **Propose only — never edit
     config.yaml without the user's OK.**
   Also scan this run's matches for systematic misses (same product
   matched badly across runs) and propose alias refinements for those.

7. **Report.** Show the user a compact table: item, per-shop price,
   cheapest shop highlighted, plus the basket summary line, the list of
   skipped items with reasons, aliases added in step 2, and end with a
   short **"Suggested improvements"** section listing the proposals from
   step 6 (or "none" if the tables already cover everything).

## Notes

- Never edit `config.yaml` exclusions without telling the user.
- Prices are cached 6h; pass `--no-cache` only if the user asks for
  fresh prices.
- The shops and the list source are config, not code: to change them,
  edit `config.yaml` (`shops:`, `source:`), not this skill.
