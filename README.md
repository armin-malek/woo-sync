# WooCommerce Sync Suite

A Python CLI tool to synchronize products and categories between WooCommerce sites.
Sites are stored in a local SQLite database (`sites.db`); any configured site can be
the source and one or more sites can be selected as destinations.

## Features

- ✅ Manage sites in a local database (`sites_cli.py`, the interactive menu, or the `woo_sync.py sites` commands)
- ✅ Sync categories and products from one source to one or **multiple destinations**
- ✅ Dry-run previews for every operation
- ✅ Taxonomy mirror (names, slugs, parents, legacy cleanup, per-pair redirect maps)
- ✅ One-shot full sync mode
- ✅ Export categories/products to JSON
- ✅ Test API connections
- ✅ Rich console output
- ✅ **Fully non-interactive CLI** — every menu action is available as a terminal subcommand with `--json` output and proper exit codes for automation

## Installation

1. Clone or download this repository
2. Install dependencies:

```bash
pip install -r requirements.txt
```

## Configuration

Sites live in `sites.db` (gitignored — it contains API credentials). Add them with
the CLI:

```bash
python sites_cli.py add shop1 \
  --domain https://shop1.example.com \
  --key ck_xxxxxxxx \
  --secret cs_xxxxxxxx

python sites_cli.py list          # list sites (add --test to check connectivity)
python sites_cli.py show shop1
python sites_cli.py update shop1 --domain https://new.example.com
python sites_cli.py remove shop1
python sites_cli.py test          # test connectivity for all sites
```

If `sites.db` does not exist yet, it is created automatically and seeded once from
the legacy `.env` (`SITE_1_*`, `SITE_2_*`). You can also import an `.env` manually
with `python sites_cli.py import-env`. After that, `.env` is no longer used for
sync operations.

**Note:** Make sure your WooCommerce API keys have read/write permissions for products/categories.

## Usage

### Interactive menu

Start the interactive menu:

```bash
python woo_sync.py
```

Sites are managed in **Manage Sites** (list/test, add, update, remove, import from
`.env`). Every sync operation asks you to pick:

1. **Source site** — one site from the database.
2. **Destination site(s)** — one or more other sites (`1`, `1,3`, `1-3`, or `all`).

Each destination is processed independently, so a failure on one destination does
not stop the others. When more than one destination is selected, a summary table
is printed at the end.

### Non-interactive CLI (for scripts, cron and other software)

Passing any arguments to `woo_sync.py` switches it from the menu to a
**non-interactive** CLI. Every menu action has a matching subcommand. See the
dedicated reference below.

```bash
python woo_sync.py --help            # list command groups
python woo_sync.py products --help   # list commands in a group
python woo_sync.py products sync -h  # full option list for one command
```

---

## CLI Reference (automation / AI agents)

### Global conventions

- **Program**: `python woo_sync.py <group> <command> [OPTIONS]`
- **Site references**: anywhere a site is accepted (`-s`, `-d`, `DEST=OFFSET`,
  `sites` commands) you can pass the site **name**, **numeric ID**, or **domain**
  stored in `sites.db` (e.g. `-s shop1`, `-s 1`, `-s https://shop1.example.com`).
- **Source & destinations**: `-s/--source` takes exactly one site.
  `-d/--dest` takes one or more destinations. It is repeatable
  (`-d a -d b`), accepts comma-separated values (`-d a,b`), and the keyword
  `all` expands to every configured site except the source (`-d all`).
  The source can never also be a destination.
- **Destructive confirmations**: commands that modify sites (`categories sync`,
  `products sync`, `products price-stock`, `mirror apply`, `mirror cleanup`,
  `full-sync run`, `sites remove`) **never prompt**. They refuse to run and exit
  with code `2` unless `--yes` is passed.
- **Dry runs**: `categories preview`, `products preview`, `mirror preview` and
  `full-sync preview` write nothing to any site.
- **JSON mode**: every command accepts `--json`. In JSON mode all human logs go
  to **stderr** and a single JSON object is written to **stdout**. On success it
  starts with `"ok": true`; on a runtime error `{"ok": false, "error": "..."}`
  is printed to stdout and the exit code is `1`.
- **Exit codes**: `0` = success, `1` = operation/API failure (including partial
  per-destination failures — inspect `failed`/`errors` in JSON or the summary
  table), `2` = usage error or missing `--yes`.
- **Per-destination isolation**: in multi-destination commands each destination
  runs independently. If one fails, the others still run and the command exits `1`.
- **Price offsets**: `--price-offset EXPR` applies to all destinations
  (`0` = keep prices, `-15%` = percent decrease, `+20000` = static increase).
  `--dest-offset DEST=EXPR` overrides the offset for one destination and may be
  repeated (e.g. `--dest-offset shop2=-15% --dest-offset shop3=+50000`).
- **Environment / paths**: `sites.db` lives next to the scripts; override with
  the `WOO_SYNC_DB` environment variable. Sync artifacts go under `categories/`
  (see [Data files](#data-files)).

### Command map (interactive menu → CLI)

| Menu path | CLI command |
|---|---|
| Manage Sites → List / Test Sites | `sites list [--test]` |
| Manage Sites → Add Site | `sites add NAME --domain URL --key CK --secret CS` |
| Manage Sites → Update Site | `sites update NAME [--name] [--domain] [--key] [--secret]` |
| Manage Sites → Remove Site | `sites remove NAME --yes` |
| Manage Sites → Import Sites from .env | `sites import-env [--file PATH]` |
| (connectivity test) | `sites test [NAME]` |
| Category Sync → Compare Categories | `categories compare -s SRC -d DST` |
| Category Sync → Preview Sync (Dry Run) | `categories preview -s SRC -d DST` |
| Category Sync → Sync Categories (Create New) | `categories sync -s SRC -d DST --yes` |
| Category Sync → Sync Categories (Create + Update) | `categories sync -s SRC -d DST --update --yes` |
| Product Sync → Compare Products | `products compare -s SRC -d DST` |
| Product Sync → Preview Sync (Dry Run) | `products preview -s SRC -d DST` |
| Product Sync → Sync Products (Create New) | `products sync -s SRC -d DST --yes` |
| Product Sync → Sync Products (Create + Update) | `products sync -s SRC -d DST --update --yes` |
| Product Sync → Sync Prices + Stock Only | `products price-stock -s SRC -d DST --yes` |
| Taxonomy Mirror → Preview Mirror | `mirror preview -s SRC -d DST` |
| Taxonomy Mirror → Apply Structure | `mirror apply -s SRC -d DST --yes` |
| Taxonomy Mirror → Remove Legacy Categories | `mirror cleanup -s SRC -d DST --yes` |
| Full Sync → Preview Full Sync | `full-sync preview -s SRC -d DST` |
| Full Sync → Run Full Sync | `full-sync run -s SRC -d DST --yes` |
| Export Data → Export Categories | `export categories -s SRC [-o FILE]` |
| Export Data → Export Products | `export products -s SRC [-o FILE]` |

### Command details

#### `sites` — manage `sites.db`

```bash
python woo_sync.py sites list                          # table of sites (no network calls)
python woo_sync.py sites list --test --json            # add connectivity status per site
python woo_sync.py sites add shop1 --domain https://shop1.example \
    --key ck_xxx --secret cs_xxx
python woo_sync.py sites update shop1 --domain https://new.example   # blank fields unchanged
python woo_sync.py sites remove shop1 --yes
python woo_sync.py sites test                          # test all sites (exit 1 if any fail)
python woo_sync.py sites test shop1
python woo_sync.py sites import-env                    # import legacy .env into the DB
```

All `sites` commands accept `--json`. Secrets are never included in output; only
masked values are returned. If `sites.db` does not exist it is created and seeded
from `.env` automatically on first use.

#### `categories` — compare / preview / sync categories

```bash
python woo_sync.py categories compare -s shop1 -d shop2 --json
python woo_sync.py categories preview -s shop1 -d all
python woo_sync.py categories sync -s shop1 -d shop2 --yes
python woo_sync.py categories sync -s shop1 -d shop2,shop3 --update --yes --json
```

`categories sync` creates missing categories on every destination. Add `--update`
to also overwrite description/display/image of existing categories.

#### `products` — compare / preview / sync products

```bash
python woo_sync.py products compare -s shop1 -d shop2 --json
python woo_sync.py products preview -s shop1 -d shop2 --price-offset -15%
python woo_sync.py products sync -s shop1 -d shop2 --update --yes
python woo_sync.py products sync -s shop1 -d all \
    --update --price-offset 0 --dest-offset shop2=-15% --dest-offset shop3=+20000 --yes
python woo_sync.py products price-stock -s shop1 -d shop2 --price-offset +5% --yes
```

Key options for `products sync` / `products preview`:

| Option | Default | Meaning |
|---|---|---|
| `--update` | off | Also update existing matched products (sync only). |
| `--sync-price` / `--no-sync-price` | `--sync-price` | Touch prices or leave them untouched. |
| `--sync-stock` / `--no-sync-stock` | `--sync-stock` | Touch stock status/quantity. |
| `--uuid-matching` / `--no-uuid-matching` | `--uuid-matching` | Tag source products missing the sync UUID meta field (source is modified). Products with UUIDs match by UUID first, then SKU, then name. |
| `--remove-orphans` / `--keep-orphans` | preview: `--remove-orphans`; sync: `--keep-orphans` | Delete destination products with no matching source product. Never enabled in `price-stock`. |
| `--price-offset` | `0` | Offset for every destination. |
| `--dest-offset DEST=EXPR` | — | Per-destination override (repeatable). |
| `--yes` | off | Required for `products sync` and `products price-stock`. |

`products price-stock` only updates price/stock of already-matched products; it
creates nothing, deletes nothing and touches no other fields.

#### `mirror` — taxonomy mirror

```bash
python woo_sync.py mirror preview -s shop1 -d shop2
python woo_sync.py mirror apply -s shop1 -d shop2 --yes
python woo_sync.py mirror cleanup -s shop1 -d shop2 --yes
```

- `preview` shows every create/rename/slug/parent change, no writes.
- `apply` writes names/slugs/parents plus the per-pair ID/redirect map files.
- `cleanup` deletes legacy/duplicate destination categories tracked in the pair
  map; merged categories move their products to the target first, non-empty
  delete-only categories are skipped and reported. Destination-only categories
  are never modified.

#### `full-sync` — one-shot run (preferred for automation)

```bash
python woo_sync.py full-sync preview -s shop1 -d all --json
python woo_sync.py full-sync run -s shop1 -d all \
    --price-offset 0 --dest-offset shop3=+20000 --yes --json
```

`full-sync run` executes, per destination, in this safe order:
1. Taxonomy mirror (`apply_structure`) + persisted ID map/redirect files.
2. Product sync (`update_existing=True`, prices+stock on, using the ID map).
3. Legacy cleanup (`cleanup_legacy`).
4. Verification report table.

`full-sync preview` runs all three stages as dry runs for every destination.
Options: `--price-offset`, `--dest-offset`, `--remove-orphans/--keep-orphans`
(default keep), `--uuid-matching/--no-uuid-matching` (default on), `--yes` (run only).
JSON result shape:

```json
{
  "ok": true,
  "source": "shop1",
  "succeeded": ["shop2"],
  "failed": [],
  "errors": {},
  "price_offsets": {"1": "0", "2": "0"}
}
```

#### `export` — write JSON exports

```bash
python woo_sync.py export categories -s shop1           # -> shop1_categories.json
python woo_sync.py export products -s shop1 -o /tmp/p.json --json
```

Without `-o/--output`, files are written to the current working directory as
`<site>_categories.json` / `<site>_products.json`.

### Examples for other software to call

```bash
# Safe pre-flight check, machine-readable only on stdout
python woo_sync.py full-sync preview -s shop1 -d all --json 2>/dev/null

# CI/cron: run full sync and fail the job if any destination failed
python woo_sync.py full-sync run -s shop1 -d all --yes --json

# Only push prices (e.g. after a price update) to two shops
python woo_sync.py products price-stock -s shop1 -d shop2,shop3 \
    --price-offset 0 --yes --json
```

## One-shot full sync

**Main menu → Full Sync** runs everything for every selected destination in the
safe order:

1. Taxonomy mirror — creates/renames/re-slugs/reparents categories and writes
   `categories/maps/<source>__<destination>.json` +
   `categories/maps/<source>__<destination>_redirects.csv`.
2. Product sync — creates/updates products, prices, stock, images and meta using
   the persisted ID map (it refuses to run with unmapped categories).
3. Legacy cleanup — deletes destination categories that no longer exist on the
   source, plus duplicate categories created by an earlier additive sync. Merged
   categories move their products to the mapped target first; non-empty
   delete-only categories are skipped and reported.
4. Verification table — missing categories, name/slug/parent mismatches,
   products without a category, and destination-only categories.

Choose **Preview Full Sync** first: it runs every stage as a dry run for all
selected destinations. Options asked once for the whole run: a **separate price
offset per destination** (default `0` = same prices), whether to delete
destination products that don't exist on the source (default No), and whether to
tag source products with sync UUIDs (default Yes).

### Mirror the taxonomy only

**Main menu → Taxonomy Mirror** applies names, slugs, parents and legacy cleanup
to the selected destinations without touching products:

1. **Preview Mirror** — shows every create, rename, slug and parent change.
2. **Apply Structure** — writes the changes and the per-pair ID/redirect maps.
3. **Remove Legacy Categories** — deletes destination categories that no longer
   exist on the source. Merged categories move their products to the configured
   target (`categories/mirror_config.json`); non-empty delete-only categories
   are skipped and reported.

Destination-only categories are never modified or deleted.

### Other menus

- **Category Sync** — compare / preview / sync / update categories per destination.
- **Product Sync** — compare / preview / sync products, or update prices + stock only.
  When several destinations are selected, the price offset is asked once per destination.
- **Export Data** — select a site and export categories or products to JSON.
- **Manage Sites** — list/test, add, update, remove, import from `.env`.

## Data files

| File | Purpose |
|---|---|
| `sites.db` | Site credentials (gitignored, seeded from `.env` on first run) |
| `categories/maps/<src>__<dst>.json` | Per-pair category ID map, tombstones, duplicates |
| `categories/maps/<src>__<dst>_redirects.csv` | Per-pair redirect map for changed URLs |
| `categories/mirror_config.json` | Legacy merge targets for taxonomy cleanup |

## Safety Features

- **Dry Run Mode**: Preview changes before applying them
- **Safe Deletion**: Categories are only deleted when empty; merged categories move products first
- **Per-destination isolation**: A failure on one destination is reported and the others continue
- **No uncategorized products**: Product/category mapping is validated before writes
- **Connection Testing**: Verifies API connections before proceeding

## Development

### Project Structure
```
woo-sync/
├── .env                    # Legacy site credentials (optional after migration)
├── sites.db                # Sites database (gitignored)
├── sites_db.py             # SQLite site store + .env import
├── sites_cli.py            # CLI to manage sites
├── woocommerce_client.py   # WooCommerce API client (resolves site from DB)
├── category_sync.py        # Category synchronization logic
├── product_sync.py         # Product synchronization logic
├── taxonomy_mirror.py      # Full taxonomy mirror + legacy cleanup
├── full_sync.py            # One-shot full sync (mirror → products → cleanup → verify)
├── sync_paths.py           # Per source/destination artifact paths
├── woo_sync.py             # Interactive menu + non-interactive CLI (all actions)
└── README.md
```

### Adding New Features
To extend this tool:

1. Add new menu entries/handlers to `woo_sync.py` and a matching `click`
   subcommand in the non-interactive CLI section of the same file
2. Extend `WooCommerceClient` for additional API endpoints
3. Update `CategorySync`/`ProductSync` for new synchronization logic
4. Use `client_for(site)` to resolve a `Site`, site ID/name or existing client

## Troubleshooting

### Common Issues

1. **Connection Failed**: Check your API credentials and make sure they have correct permissions (`python sites_cli.py test`)
2. **SSL Certificate Issues**: Some WooCommerce sites might have SSL issues. You may need to disable SSL verification in development (not recommended for production)
3. **Rate Limiting**: WooCommerce API has rate limits. Pagination is handled automatically
4. **Missing Sites**: Run `python sites_cli.py list`; if the DB is empty import `.env` with `python sites_cli.py import-env`

## Security Notes

- `sites.db` contains API credentials and is listed in `.gitignore` — never commit it
- Keep `.env` secure as well; it is no longer used once the DB is seeded
- Use read-only API keys if you only need to export data
- Regularly rotate your API keys

## License

This tool is provided as-is. Use responsibly and test in a staging environment before running on production sites.