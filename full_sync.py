"""One-shot Site 1 -> Site 2 full synchronization.

Runs the three stages in the only safe order:

    1. Taxonomy mirror   (names, slugs, parents, missing categories)
    2. Product sync      (create/update products using the persisted ID map)
    3. Legacy cleanup    (remove Site 2 categories that no longer exist on Site 1)

and then verifies the result. `preview()` runs every stage in dry-run mode.
"""
import json
import sys
import time
import uuid
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import unquote

from rich.console import Console
from rich.table import Table

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from woocommerce_client import WooCommerceClient  # noqa: E402
from taxonomy_mirror import TaxonomyMirror, MirrorError  # noqa: E402
from product_sync import ProductSync  # noqa: E402

console = Console()

MAP_PATH = ROOT / "categories" / "category_id_map.json"


class FullSyncError(Exception):
    pass


class FullSync:
    def __init__(self):
        self.source = WooCommerceClient(1)
        self.dest = WooCommerceClient(2)
        self.source.api.timeout = 60
        self.dest.api.timeout = 60

    # ------------------------------------------------------------------
    @staticmethod
    def _fetch(client: WooCommerceClient, endpoint: str,
               extra: Optional[Dict] = None) -> List[Dict]:
        items, page = [], 1
        while True:
            params = {"per_page": 100, "page": page, "orderby": "id", "order": "asc",
                      "_cb": uuid.uuid4().hex}
            if extra:
                params.update(extra)
            response = None
            for attempt in range(3):
                try:
                    response = client.api.get(endpoint, params=params)
                    break
                except Exception as exc:
                    if attempt == 2:
                        raise FullSyncError(f"GET {endpoint} failed after retries: {exc}")
                    time.sleep(2 * (attempt + 1))
            if response.status_code != 200:
                raise FullSyncError(
                    f"GET {endpoint} failed: {response.status_code} {response.text[:200]}"
                )
            batch = response.json()
            if not batch:
                break
            items.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        return items

    def _preflight(self) -> None:
        if not self.source.test_connection():
            raise FullSyncError(f"Cannot reach source site {self.source.domain}")
        if not self.dest.test_connection():
            raise FullSyncError(f"Cannot reach destination site {self.dest.domain}")

    # ------------------------------------------------------------------
    def preview(self, price_offset: str = "0", remove_orphans: bool = False,
                uuid_matching: bool = True) -> None:
        self._preflight()
        console.print("[bold]Full sync preview - Site 1 → Site 2[/bold]")
        console.print("[dim]No changes are written to either site.[/dim]\n")

        console.rule("[bold cyan]1/3 Taxonomy mirror - preview")
        mirror = TaxonomyMirror()
        mirror.prepare_map()  # writes the local ID map only, no site changes

        console.rule("[bold cyan]2/3 Product sync - preview")
        ProductSync().sync_products(
            dry_run=True,
            update_existing=True,
            sync_categories_first=False,
            sync_price=True,
            sync_stock=True,
            price_offset=price_offset,
            uuid_matching=uuid_matching,
            remove_orphans=remove_orphans,
        )

        console.rule("[bold cyan]3/3 Legacy cleanup - preview")
        mirror.cleanup_legacy(dry_run=True)

        console.print("\n[cyan]Full sync preview complete - nothing was written to either site.[/cyan]")

    # ------------------------------------------------------------------
    def run(self, price_offset: str = "0", remove_orphans: bool = False,
            uuid_matching: bool = True) -> None:
        self._preflight()
        console.print("[bold]Running full sync: Site 1 → Site 2[/bold]\n")

        console.rule("[bold cyan]1/3 Mirroring taxonomy")
        mirror = TaxonomyMirror()
        mirror.apply_structure()

        console.rule("[bold cyan]2/3 Syncing products")
        result = ProductSync().sync_products(
            dry_run=False,
            update_existing=True,
            sync_categories_first=False,
            sync_price=True,
            sync_stock=True,
            price_offset=price_offset,
            uuid_matching=uuid_matching,
            remove_orphans=remove_orphans,
        )
        if isinstance(result, dict) and result.get("error"):
            raise FullSyncError(f"Product sync failed: {result['error']}")
        if isinstance(result, dict) and result.get("errors"):
            console.print(f"[yellow]⚠ Product sync reported {len(result['errors'])} errors; "
                          f"legacy cleanup will skip anything still occupied.[/yellow]")

        console.rule("[bold cyan]3/3 Removing legacy categories")
        mirror.cleanup_legacy()

        console.rule("[bold cyan]Verification")
        self.report()

    # ------------------------------------------------------------------
    def report(self) -> None:
        src_cats = self._fetch(self.source, "products/categories")
        dst_cats = self._fetch(self.dest, "products/categories")
        src_prods = self._fetch(self.source, "products", {"status": "any"})
        dst_prods = self._fetch(self.dest, "products", {"status": "any"})

        mapping: Dict[int, int] = {}
        tombstones: Dict[str, int] = {}
        if MAP_PATH.exists():
            data = json.loads(MAP_PATH.read_text(encoding="utf-8"))
            mapping = {int(k): int(v) for k, v in data.get("map", {}).items()}
            tombstones = data.get("tombstones", {})

        dst_by_id = {c["id"]: c for c in dst_cats}
        missing, mismatched = [], []
        for sc in src_cats:
            did = mapping.get(sc["id"])
            if not did or did not in dst_by_id:
                missing.append(sc["name"])
                continue
            dc = dst_by_id[did]
            parent_expected = mapping.get(sc.get("parent") or 0, 0) if sc.get("parent") else 0
            if (dc["name"] != sc["name"]
                    or unquote(dc["slug"]) != unquote(sc["slug"])
                    or dc["parent"] != parent_expected):
                mismatched.append(sc["name"])

        mapped_dest_ids = set(mapping.values())
        dest_only = [c for c in dst_cats if c["id"] not in mapped_dest_ids]
        no_category = [p["id"] for p in dst_prods if not p.get("categories")]
        multi_category = [p["id"] for p in dst_prods if len(p.get("categories", [])) > 1]

        sku_counts = Counter(
            (p.get("sku") or "").strip().lower()
            for p in src_prods if (p.get("sku") or "").strip()
        )
        shared_skus = {sku: n for sku, n in sku_counts.items() if n > 1}

        shared_dest: Dict[int, int] = {}
        try:
            comparison = ProductSync().compare_products(src_prods, dst_prods)
            dest_hits = Counter(item["destination"]["id"] for item in comparison["existing"])
            shared_dest = {did: n for did, n in dest_hits.items() if n > 1}
        except Exception:
            pass

        table = Table(title="Full sync verification")
        table.add_column("Check", style="cyan")
        table.add_column("Result", style="green")
        table.add_row("Source categories", str(len(src_cats)))
        table.add_row("Destination categories", str(len(dst_cats)))
        table.add_row("Source categories missing on destination", str(len(missing)))
        table.add_row("Categories with name/slug/parent mismatch", str(len(mismatched)))
        table.add_row("Destination-only categories (kept)", str(len(dest_only)))
        table.add_row("Legacy categories still tracked", str(len(tombstones)))
        table.add_row("Source products", str(len(src_prods)))
        table.add_row("Destination products", str(len(dst_prods)))
        table.add_row("Destination products without category", str(len(no_category)))
        table.add_row("Destination products with 2+ categories", str(len(multi_category)))
        table.add_row("Source SKUs used by multiple products", str(len(shared_skus)))
        table.add_row("Source products sharing one destination product", str(len(shared_dest)))
        console.print(table)

        if dest_only:
            console.print("[dim]Kept destination-only categories: "
                          + ", ".join(c["name"] for c in dest_only) + "[/dim]")

        if shared_skus:
            console.print("[yellow]Source products sharing a SKU (needs manual cleanup on Site 1):[/yellow]")
            for sku, count in list(shared_skus.items())[:5]:
                names = [p["name"][:55] for p in src_prods
                         if (p.get("sku") or "").strip().lower() == sku]
                console.print(f"[yellow]  {sku} ×{count}: {names}[/yellow]")

        problems = []
        if missing:
            problems.append(f"{len(missing)} categories missing")
        if mismatched:
            problems.append(f"{len(mismatched)} category mismatches")
        if no_category:
            problems.append(f"{len(no_category)} products without a category")
        if tombstones:
            problems.append(f"{len(tombstones)} legacy categories still tracked")
        if shared_dest:
            problems.append(
                f"{len(shared_dest)} destination products are matched by multiple source products"
            )

        if problems:
            console.print("[yellow]Completed with pending items: " + "; ".join(problems) + "[/yellow]")
            if missing:
                console.print("[yellow]  Missing: " + ", ".join(missing[:10]) + "[/yellow]")
            if mismatched:
                console.print("[yellow]  Mismatched: " + ", ".join(mismatched[:10]) + "[/yellow]")
        else:
            console.print("[bold green]✓ Site 2 matches Site 1 (destination-only categories preserved)[/bold green]")
