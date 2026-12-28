"""One-shot full synchronization from one source site to one or more destinations.

For every destination the three stages run in the only safe order:

    1. Taxonomy mirror   (names, slugs, parents, missing categories)
    2. Product sync      (create/update products using the persisted ID map)
    3. Legacy cleanup    (remove destination categories that no longer exist on the source)

and then the result is verified. `preview()` runs every stage in dry-run mode.
Each destination is processed independently: a failure on one destination is
reported and the remaining destinations still run.
"""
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

from woocommerce_client import WooCommerceClient, client_for  # noqa: E402
from taxonomy_mirror import TaxonomyMirror  # noqa: E402
from product_sync import ProductSync  # noqa: E402
from sync_paths import load_pair_map  # noqa: E402

console = Console()


class FullSyncError(Exception):
    pass


class FullSync:
    def __init__(self, source=None, destinations=None):
        """Configure a full sync.

        Args:
            source: source Site, site ID/name, or WooCommerceClient (default: site ID 1)
            destinations: one or more destination Sites, IDs/names or clients
                (default: [site ID 2])
        """
        self.source = client_for(source if source is not None else 1)

        if destinations is None:
            destinations = [2]
        elif isinstance(destinations, (str, int, WooCommerceClient)) or not isinstance(
            destinations, (list, tuple, set)
        ):
            destinations = [destinations]

        ordered = []
        seen_ids = set()
        for item in destinations:
            dest = client_for(item)
            if dest.site_id == self.source.site_id or dest.domain == self.source.domain:
                raise FullSyncError(f"Destination {dest.site_name} is the same as the source site")
            if dest.site_id in seen_ids:
                continue
            seen_ids.add(dest.site_id)
            ordered.append(dest)
        if not ordered:
            raise FullSyncError("At least one destination site is required")
        self.destinations = ordered

        for client in [self.source, *self.destinations]:
            client.api.timeout = 60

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

    def _check_source(self) -> None:
        if not self.source.test_connection():
            raise FullSyncError(
                f"Cannot reach source site {self.source.site_name} ({self.source.domain})"
            )

    def _check_dest(self, dest: WooCommerceClient) -> None:
        if not dest.test_connection():
            raise FullSyncError(
                f"Cannot reach destination site {dest.site_name} ({dest.domain})"
            )

    @staticmethod
    def _dest_header(dest: WooCommerceClient, price_offset: Optional[str] = None) -> None:
        suffix = ""
        if price_offset is not None:
            parsed = ProductSync.parse_price_offset(price_offset)
            suffix = (f" — price offset: {ProductSync.describe_price_offset(parsed)}"
                      f" ({price_offset})")
        console.rule(f"[bold]Destination: {dest.site_name} ({dest.domain}){suffix}[/bold]")

    @staticmethod
    def _print_summary(rows: List[tuple], title: str) -> None:
        table = Table(title=title)
        table.add_column("Destination", style="cyan")
        table.add_column("Result", style="green")
        for name, status in rows:
            table.add_row(name, status)
        console.print(table)

    @staticmethod
    def _offset_for(dest: WooCommerceClient, default: str,
                    price_offsets: Optional[Dict] = None) -> str:
        """Look up a destination-specific raw offset (by site ID, name or domain)."""
        if not price_offsets:
            return default
        for key in (dest.site_id, dest.site_name, dest.domain):
            if key in price_offsets:
                return str(price_offsets[key])
        return default

    def _resolve_offsets(self, price_offset: str,
                         price_offsets: Optional[Dict] = None) -> Dict[int, str]:
        """Return {destination_site_id: raw offset}, validating every expression first."""
        resolved: Dict[int, str] = {}
        for dest in self.destinations:
            raw = self._offset_for(dest, price_offset, price_offsets)
            try:
                ProductSync.parse_price_offset(raw)
            except ValueError as exc:
                raise FullSyncError(f"Invalid price offset for {dest.site_name}: {exc}")
            resolved[dest.site_id] = raw
        return resolved

    # ------------------------------------------------------------------
    def preview(self, price_offset: str = "0", remove_orphans: bool = False,
                uuid_matching: bool = True,
                price_offsets: Optional[Dict] = None) -> Dict:
        self._check_source()
        offsets = self._resolve_offsets(price_offset, price_offsets)
        console.print(f"[bold]Full sync preview - {self.source.site_name} ({self.source.domain})[/bold]")
        console.print(f"[dim]{len(self.destinations)} destination(s): "
                      + ", ".join(d.site_name for d in self.destinations) + "[/dim]")
        console.print("[dim]No changes are written to either site.[/dim]\n")

        results = {"succeeded": [], "failed": []}
        for dest in self.destinations:
            dest_offset = offsets[dest.site_id]
            self._dest_header(dest, dest_offset)
            try:
                self._check_dest(dest)
                mirror = TaxonomyMirror(self.source, dest)

                console.rule(f"[bold cyan]1/3 Taxonomy mirror - preview ({dest.site_name})")
                mirror.prepare_map()  # writes the local ID map only, no site changes

                console.rule(f"[bold cyan]2/3 Product sync - preview ({dest.site_name})")
                ProductSync(self.source, dest).sync_products(
                    dry_run=True,
                    update_existing=True,
                    sync_categories_first=False,
                    sync_price=True,
                    sync_stock=True,
                    price_offset=dest_offset,
                    uuid_matching=uuid_matching,
                    remove_orphans=remove_orphans,
                )

                console.rule(f"[bold cyan]3/3 Legacy cleanup - preview ({dest.site_name})")
                mirror.cleanup_legacy(dry_run=True)
                results["succeeded"].append(dest.site_name)
            except Exception as exc:
                results["failed"].append((dest.site_name, str(exc)))
                console.print(f"[red]✗ Preview failed for {dest.site_name}: {exc}[/red]")

        console.print()
        self._print_summary(
            [(n, "[green]preview OK[/green]") for n in results["succeeded"]]
            + [(n, f"[red]failed: {e}[/red]") for n, e in results["failed"]],
            "Full sync preview summary",
        )
        if results["succeeded"]:
            console.print("[cyan]Full sync preview complete - nothing was written to either site.[/cyan]")
        return results

    # ------------------------------------------------------------------
    def run(self, price_offset: str = "0", remove_orphans: bool = False,
            uuid_matching: bool = True,
            price_offsets: Optional[Dict] = None) -> Dict:
        self._check_source()
        offsets = self._resolve_offsets(price_offset, price_offsets)
        console.print(f"[bold]Running full sync: {self.source.site_name} ({self.source.domain})[/bold]")
        console.print(f"[dim]{len(self.destinations)} destination(s): "
                      + ", ".join(d.site_name for d in self.destinations) + "[/dim]\n")

        results = {"succeeded": [], "failed": []}
        for dest in self.destinations:
            dest_offset = offsets[dest.site_id]
            self._dest_header(dest, dest_offset)
            try:
                self._check_dest(dest)
                mirror = TaxonomyMirror(self.source, dest)

                console.rule(f"[bold cyan]1/3 Mirroring taxonomy ({dest.site_name})")
                mirror.apply_structure()

                console.rule(f"[bold cyan]2/3 Syncing products ({dest.site_name})")
                result = ProductSync(self.source, dest).sync_products(
                    dry_run=False,
                    update_existing=True,
                    sync_categories_first=False,
                    sync_price=True,
                    sync_stock=True,
                    price_offset=dest_offset,
                    uuid_matching=uuid_matching,
                    remove_orphans=remove_orphans,
                )
                if isinstance(result, dict) and result.get("error"):
                    raise FullSyncError(f"Product sync failed: {result['error']}")
                if isinstance(result, dict) and result.get("errors"):
                    console.print(f"[yellow]⚠ Product sync reported {len(result['errors'])} errors; "
                                  f"legacy cleanup will skip anything still occupied.[/yellow]")

                console.rule(f"[bold cyan]3/3 Removing legacy categories ({dest.site_name})")
                mirror.cleanup_legacy()

                console.rule(f"[bold cyan]Verification ({dest.site_name})")
                self.report(dest)
                results["succeeded"].append(dest.site_name)
            except Exception as exc:
                results["failed"].append((dest.site_name, str(exc)))
                console.print(f"[red]✗ Sync failed for {dest.site_name}: {exc}[/red]")

        console.print()
        self._print_summary(
            [(n, "[green]synchronized[/green]") for n in results["succeeded"]]
            + [(n, f"[red]failed: {e}[/red]") for n, e in results["failed"]],
            "Full sync summary",
        )
        return results

    # ------------------------------------------------------------------
    def report(self, destination=None) -> None:
        """Verify one destination against the source (default: first destination)."""
        if destination is None:
            dest = self.destinations[0]
        else:
            dest = client_for(destination)
        self._report_one(dest)

    def _report_one(self, dest: WooCommerceClient) -> None:
        src_cats = self._fetch(self.source, "products/categories")
        dst_cats = self._fetch(dest, "products/categories")
        src_prods = self._fetch(self.source, "products", {"status": "any"})
        dst_prods = self._fetch(dest, "products", {"status": "any"})

        mapping: Dict[int, int] = {}
        tombstones: Dict[str, int] = {}
        data = load_pair_map(self.source.site, dest.site)
        if data:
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
            comparison = ProductSync(self.source, dest).compare_products(src_prods, dst_prods)
            dest_hits = Counter(item["destination"]["id"] for item in comparison["existing"])
            shared_dest = {did: n for did, n in dest_hits.items() if n > 1}
        except Exception:
            pass

        src_name = self.source.site_name
        dst_name = dest.site_name
        table = Table(title=f"Full sync verification — {src_name} → {dst_name}")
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
            console.print(f"[yellow]Source products sharing a SKU (needs manual cleanup on {src_name}):[/yellow]")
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
            console.print(f"[bold green]✓ {dst_name} matches {src_name} "
                          f"(destination-only categories preserved)[/bold green]")
