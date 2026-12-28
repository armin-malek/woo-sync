# WooCommerce Sync Suite

A Python CLI tool to synchronize products and categories between WooCommerce sites.
Sites are stored in a local SQLite database (`sites.db`); any configured site can be
the source and one or more sites can be selected as destinations.

## Features

- ✅ Manage sites in a local database (`sites_cli.py` or the interactive Manage Sites menu)
- ✅ Sync categories and products from one source to one or **multiple destinations**
- ✅ Dry-run previews for every operation
- ✅ Taxonomy mirror (names, slugs, parents, legacy cleanup, per-pair redirect maps)
- ✅ One-shot full sync mode
- ✅ Export categories/products to JSON
- ✅ Test API connections
- ✅ Rich console output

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
python sites_cli.py add mrkhareji \
  --domain https://mrkhareji.ir \
  --key ck_xxxxxxxx \
  --secret cs_xxxxxxxx

python sites_cli.py list          # list sites (add --test to check connectivity)
python sites_cli.py show mrkhareji
python sites_cli.py update mrkhareji --domain https://new.example.ir
python sites_cli.py remove mrkhareji
python sites_cli.py test          # test connectivity for all sites
```

If `sites.db` does not exist yet, it is created automatically and seeded once from
the legacy `.env` (`SITE_1_*`, `SITE_2_*`). You can also import an `.env` manually
with `python sites_cli.py import-env`. After that, `.env` is no longer used for
sync operations.

**Note:** Make sure your WooCommerce API keys have read/write permissions for products/categories.

## Usage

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
├── woo_sync.py             # Interactive menu CLI
└── README.md
```

### Adding New Features
To extend this tool:

1. Add new menu entries/handlers to `woo_sync.py`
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