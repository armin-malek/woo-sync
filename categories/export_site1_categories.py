#!/usr/bin/env python3
"""
Export all product categories from a configured site to a JSON file.

The site is selected from sites.db by name or ID (see sites_cli.py list).

Run from anywhere:
    python categories/export_site1_categories.py
    python categories/export_site1_categories.py --site mrkhareji
    python categories/export_site1_categories.py --site 2 --output categories/my_export.json
"""
import argparse
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

CATEGORIES_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CATEGORIES_DIR.parent
sys.path.insert(0, str(PROJECT_ROOT))

from woocommerce_client import WooCommerceClient  # noqa: E402
from sites_db import SitesDB  # noqa: E402

PER_PAGE = 100


def fetch_all_categories(client: WooCommerceClient) -> list:
    """Fetch every category, paginating by stable ID order.

    A cache-busting param is sent because this site's LiteSpeed cache can
    serve different stale result sets for the same paginated endpoint.
    """
    categories = []
    page = 1
    declared_total = None
    while True:
        response = client.api.get(
            "products/categories",
            params={
                "per_page": PER_PAGE,
                "page": page,
                "orderby": "id",
                "order": "asc",
                "_cb": uuid.uuid4().hex,
            },
        )
        if response.status_code != 200:
            raise RuntimeError(
                f"Failed to fetch categories page {page}: "
                f"{response.status_code} - {response.text}"
            )

        if page == 1:
            raw_total = response.headers.get("X-WP-Total")
            declared_total = int(raw_total) if raw_total else None

        batch = response.json()
        if not batch:
            break

        categories.extend(batch)
        if len(batch) < PER_PAGE:
            break

        page += 1

    if declared_total is not None and len(categories) != declared_total:
        print(
            f"Warning: API reports {declared_total} categories "
            f"but {len(categories)} were fetched"
        )

    return categories


def export_categories(output_path: Path, site) -> tuple:
    """Fetch every product category from the given site and write it to output_path."""
    client = WooCommerceClient(site)

    if not client.test_connection():
        raise RuntimeError(f"Cannot reach {client.site_name} API at {client.domain}")

    categories = fetch_all_categories(client)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "site": client.domain,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "count": len(categories),
        "categories": categories,
    }
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    return categories, output_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Export all product categories from a configured site to JSON.")
    parser.add_argument(
        "--site",
        default=None,
        help="Site name or ID from sites.db (default: first configured site)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output JSON path (default: categories/<site>_categories.json)",
    )
    args = parser.parse_args()

    try:
        db = SitesDB()
        site = db.require(args.site) if args.site else (db.list()[0] if db.count() else None)
        if site is None:
            raise RuntimeError("No sites configured. Add one with: python sites_cli.py add ...")
        output_path = args.output or (CATEGORIES_DIR / f"{site.name}_categories.json")
        categories, output_path = export_categories(output_path, site)
    except Exception as e:
        print(f"Export failed: {e}")
        return 1

    ids = {c["id"] for c in categories}
    top_level = sum(1 for c in categories if not c.get("parent"))
    orphans = [c for c in categories if c.get("parent") and c["parent"] not in ids]

    print(f"Exported {len(categories)} categories ({top_level} top-level) from {site.name} ({site.domain})")
    print(f"Saved to {output_path}")
    if orphans:
        print(
            f"Note: {len(orphans)} categor{'y' if len(orphans) == 1 else 'ies'} reference "
            f"a parent that no longer exists on the site: "
            + ", ".join(f"{c['name']} (id {c['id']} -> parent {c['parent']})" for c in orphans)
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
