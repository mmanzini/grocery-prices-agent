# grocery-prices-agent

Scan your grocery list, compare item prices across supermarkets, and write a
where-to-buy suggestion back to the list.

> **Built for the Netherlands 🇳🇱** — the bundled shop adapters cover Dutch
> supermarkets: **Albert Heijn**, **Jumbo** and **DekaMarkt** (plus an Aldi NL
> adapter whose API is currently dead, see status table below). The
> architecture is shop-pluggable, so adapters for other countries' chains can
> be added without touching the core — but out of the box this is useful to
> people who do their groceries in the Netherlands.

```
Item                            AH                  Deka                Jumbo
--------------------------------------------------------------------------------
paper towels                    €3.59               €1.49               €5.49
2x milk 1L                      €5.39 ★             €1.79               €1.69
eggs                            €8.15 ★             €3.99               €4.29
--------------------------------------------------------------------------------
TOTAL                           €17.13              €7.27               €11.47
coverage                        3/3                 3/3                 3/3
```

Each list item gets a note like `🏷 Jumbo €1.69 · Deka €1.79 · AH €5.39★ | q:
halfvolle melk | 2026-06-12`, and the list gets one summary entry:
`🛒 Cheapest: Deka €7.27 (Jumbo €11.47 · AH €17.13) on 3 comparable items …`.
Notes are idempotent — re-running replaces the agent's own marker lines and
never touches text you wrote yourself.

Works two ways:

- **Standalone CLI** — no AI involved, plain Python.
- **Claude Code plugin** — adds a `/grocery-prices` skill that wraps the CLI
  and handles what code can't: translating list items to catalogue search
  terms (it grows your alias table over time) and sanity-checking fuzzy
  matches.

## Installation

Requires Python 3.12+.

```bash
git clone https://github.com/mmanzini/grocery-prices-agent.git
cd grocery-prices-agent
python3.12 -m venv .venv
.venv/bin/pip install -e .

# Your local copies of the config files (both are gitignored):
cp config.example.yaml config.yaml
cp aliases.example.yaml aliases.yaml
```

**Using the Todoist source?** Get your API token from Todoist → Settings →
Integrations → Developer, and put it in a `.env` file next to `config.yaml`:

```
TODOIST_API_TOKEN=your-token-here
```

Then point `source.todoist.project` in `config.yaml` at your list's project
name and try a dry run:

```bash
.venv/bin/grocery-prices-agent compare
```

**Using a plain text file instead?** Set `source.type: textfile` — zero
setup, one item per line in `basket.txt`. Suggestions go to a sibling
`basket.txt.report.txt`.

## Usage

```bash
.venv/bin/grocery-prices-agent compare          # dry run, writes nothing
.venv/bin/grocery-prices-agent run              # compare AND write suggestions back
.venv/bin/grocery-prices-agent lookup "2x milk 1L"
.venv/bin/grocery-prices-agent cache --clear
```

All commands take `--json` for machine-readable output, `--no-cache` to skip
the 6h price cache, and `-c path/to/config.yaml`.

## Customisation

Everything lives in `config.yaml` — see `config.example.yaml` for the full
reference.

### Shops

```yaml
shops: [ah, dekamarkt, jumbo]
```

Remove or add keys freely. Built-in: `ah` (Albert Heijn), `dekamarkt`,
`jumbo`, `aldi` (disabled by default, see status table).

### List source

```yaml
source:
  type: todoist             # or: textfile
  todoist:
    project: "Grocery list" # project name, case-insensitive
    token_env: TODOIST_API_TOKEN
  textfile:
    path: basket.txt
```

### Exclusions

Items matching these regexes (case-insensitive) are skipped from the price
scan and annotated with the reason instead — pharmacy items, things you buy
elsewhere, entries too vague to shop for:

```yaml
exclusions:
  - match: "ibuprofen|paracetamol"
    reason: "pharmacy item"
  - match: "^fruit$"
    reason: "too vague"
```

### Alias table (`aliases.yaml`)

Maps your list items to catalogue search queries. This is where accuracy
comes from — translations, brand-to-generic mappings, and pinning vague
descriptions to the exact products you buy. Lookup is case-insensitive.

```yaml
# translation: your list language -> shop catalogue language
milk: halfvolle melk
eggs: eieren

# brand name -> generic catalogue term
scottex: keukenpapier

# one vague item -> the concrete products you actually mean,
# each priced on its own line
chocolate cereal:
  - kellogg's coco pops
  - kellogg's honey loops
```

List items support a quantity prefix (`2x milk`) and pack-size hints
(`milk 1L`, `cheese 500g`) which bias matching toward the right pack.

### Adding a shop

1. Create `src/grocery_agent/shops/<shop>.py` implementing the `ShopAdapter`
   protocol (`shops/base.py`): a `store` key, a `label`, and an async
   `search(client, item, limit) -> list[Product]`.
2. Register the class in `REGISTRY` in `shops/__init__.py`.
3. Add the key to `shops:` in your config.

Adapters should fail loudly (raise on non-2xx) — the comparator treats an
adapter error as "no result from this shop" for that item, so a broken
endpoint shows up as missing prices, never as wrong prices.

### Adding a list source

1. Create `src/grocery_agent/sources/<source>.py` implementing the
   `ListSource` protocol (`sources/base.py`): `read_items()`,
   `write_item_note(item, note)`, `write_summary(text)`.
2. Register a builder in `REGISTRY` in `sources/__init__.py`.
3. Point `source.type` at it in your config.

Write-backs must stay idempotent: replace only lines starting with the
markers in `report.py` (🏷 ⏭ 🛒), preserve everything else.

## Claude Code plugin

The repo doubles as a Claude Code plugin (`.claude-plugin/plugin.json` +
`skills/grocery-prices/`). Install it (e.g. from a marketplace listing, or
symlink the repo into your plugins directory) and say `/grocery-prices`. The
skill runs the CLI, fills gaps in `aliases.yaml` by translating unmatched
items, double-checks fuzzy matches, then writes back.

## Shop API status (2026-06-12)

All four adapters use the unofficial APIs the shops' own apps/sites use — no
scraping, no paid services. They're undocumented and can drift:

| Shop | Endpoint | Status |
|---|---|---|
| Albert Heijn | `api.ah.nl` mobile API, anonymous token + `X-Application: AHWEBSHOP` | ✅ working |
| DekaMarkt | `web-deka-gateway.dekamarkt.nl/graphql`, `storeId=283` (full catalogue) | ✅ working |
| Jumbo | `www.jumbo.com/api/graphql`, requires `apollographql-client-name` header; prices in cents | ✅ working |
| Aldi NL | `webservice.aldi.nl/api/v1/articlesearch` | ⚠️ answers 200 but the catalogue is empty — disabled in the default config |

Jumbo's legacy `mobileapi.jumbo.com` rejects non-app TLS clients; the web
GraphQL gateway above is the working route. Todoist's REST v2 API returns
`410 Gone` — the source uses the unified `api.todoist.com/api/v1` API.

## Limitations

- **Pack-size asymmetry** — shops sell different pack sizes, so per-item
  cheapest can compare a 2L bottle to a 1L carton. Pack hints in the list
  and the size-aware reranker reduce but don't eliminate this. The summary
  is computed only over items every shop matched.
- **Matching is fuzzy, not semantic** — a query can match a themed product
  ("banana sweets" for "banana"). The skill layer catches most of these; the
  `Matches:` output exists so you can check the rest.
- **National prices** — branch-level pricing isn't wired up (DekaMarkt
  supports it via `storeId`).
