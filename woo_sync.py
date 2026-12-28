#!/usr/bin/env python3
"""
WooCommerce Sync Suite - Interactive CLI
Move products and categories between WooCommerce sites.

Sites are stored in sites.db (manage them with sites_cli.py or the Manage Sites
menu). Any configured site can be the source and one or more sites can be
selected as destinations.
"""
import sys
from typing import List, Optional

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from sites_db import DEFAULT_ENV_PATH, Site, SiteError, SitesDB
from woocommerce_client import WooCommerceClient
from category_sync import CategorySync
from product_sync import ProductSync

console = Console()


def print_header():
    """Print the application header."""
    console.clear()
    console.print(Panel(
        "[bold cyan]WooCommerce Sync Suite[/bold cyan]\n"
        "[dim]Sync products and categories between two WooCommerce sites[/dim]",
        border_style="cyan",
        width=60
    ))


def press_enter():
    """Wait for the user to press Enter, tolerating closed/piped input."""
    try:
        console.input("\n  [dim]Press Enter to continue...[/dim]")
    except (EOFError, KeyboardInterrupt):
        pass


def run_menu(title: str, options):
    """
    Display an interactive menu and dispatch selected options.

    Args:
        title: Menu title shown in the panel
        options: List of (label, handler) tuples. Selecting the handler runs it.
    """
    while True:
        print_header()

        lines = []
        for i, (label, _) in enumerate(options, 1):
            lines.append(f"  [bold]{i}[/bold]. {label}")
        lines.append(f"  [bold]0[/bold]. Back")

        console.print(Panel("\n".join(lines), title=f"[bold]{title}[/bold]", width=60, border_style="blue"))

        try:
            choice = console.input("\n  [bold]Select an option:[/bold] ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[yellow]Returning to previous menu...[/yellow]")
            return

        if choice == '0':
            return

        try:
            idx = int(choice)
        except ValueError:
            console.print("[red]  Invalid input - enter a number.[/red]")
            press_enter()
            continue

        if 1 <= idx <= len(options):
            try:
                options[idx - 1][1]()
            except Exception as e:
                console.print(f"[red]  ❌ Error: {str(e)}[/red]")
            press_enter()
        else:
            console.print("[red]  Invalid option number.[/red]")
            press_enter()


def confirm_action(message: str) -> bool:
    """Ask the user to confirm a destructive action."""
    try:
        answer = console.input(f"  [yellow]{message}[/yellow] [bold](y/N):[/bold] ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return False
    return answer in ('y', 'yes')


def get_filename(prompt: str, default: str) -> str:
    """Ask the user for a filename, returning the default if empty."""
    try:
        answer = console.input(f"  {prompt} [bold](default: {default}):[/bold] ").strip()
    except (EOFError, KeyboardInterrupt):
        return default
    return answer or default


# ---------------------------------------------------------------------------
# Site management / selection helpers
# ---------------------------------------------------------------------------

def _sites_db() -> SitesDB:
    return SitesDB()


def _site_choices_table(sites: List[Site], title: str) -> Table:
    table = Table(title=title)
    table.add_column("#", style="bold")
    table.add_column("ID", style="cyan")
    table.add_column("Name", style="green")
    table.add_column("Domain")
    for idx, site in enumerate(sites, 1):
        table.add_row(str(idx), str(site.id), site.name, site.domain)
    return table


def _parse_selection(text: str, size: int) -> List[int]:
    """Parse '1,3', '1-3' or 'all' into 1-based indexes."""
    text = text.strip().lower()
    if not text:
        return []
    if text in ("all", "*"):
        return list(range(1, size + 1))
    picked = set()
    for part in text.replace(" ", ",").split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            lo_s, hi_s = part.split("-", 1)
            if not (lo_s.isdigit() and hi_s.isdigit()):
                raise ValueError(text)
            lo, hi = int(lo_s), int(hi_s)
            if lo < 1 or hi > size or lo > hi:
                raise ValueError(text)
            picked.update(range(lo, hi + 1))
        else:
            if not part.isdigit() or not (1 <= int(part) <= size):
                raise ValueError(text)
            picked.add(int(part))
    return sorted(picked)


def select_site(title: str = "Select a site") -> Optional[Site]:
    """Prompt for a single site from the database."""
    sites = _sites_db().list()
    if not sites:
        console.print("[yellow]No sites configured yet. Use Manage Sites → Add Site (or sites_cli.py) first.[/yellow]")
        return None
    console.print(_site_choices_table(sites, title))
    try:
        raw = console.input("\n  [bold]Site number[/bold] (empty to cancel): ").strip()
    except (EOFError, KeyboardInterrupt):
        console.print("\n[yellow]Cancelled.[/yellow]")
        return None
    if not raw:
        console.print("[yellow]Cancelled.[/yellow]")
        return None
    try:
        indexes = _parse_selection(raw, len(sites))
    except ValueError:
        console.print("[red]  Invalid selection.[/red]")
        return None
    if len(indexes) != 1:
        console.print("[red]  Pick exactly one site.[/red]")
        return None
    site = sites[indexes[0] - 1]
    console.print(f"  Selected: [green]{site.name}[/green] ({site.domain})")
    return site


def select_destinations(source: Site) -> Optional[List[Site]]:
    """Prompt for one or more destination sites (excluding the source)."""
    sites = [s for s in _sites_db().list() if s.id != source.id]
    if not sites:
        console.print("[yellow]No other sites configured to use as destination.[/yellow]")
        return None
    console.print(_site_choices_table(sites, f"Select destination(s) for {source.name}"))
    console.print("  [dim]Pick one or more: 1 | 1,3 | 1-2 | all[/dim]")
    try:
        raw = console.input(
            "\n  [bold]Destination number(s)[/bold] (empty to cancel): "
        ).strip()
    except (EOFError, KeyboardInterrupt):
        console.print("\n[yellow]Cancelled.[/yellow]")
        return None
    if not raw:
        console.print("[yellow]Cancelled.[/yellow]")
        return None
    try:
        indexes = _parse_selection(raw, len(sites))
    except ValueError:
        console.print("[red]  Invalid selection.[/red]")
        return None
    if not indexes:
        return None
    dests = [sites[i - 1] for i in indexes]
    console.print("  Selected destination(s): "
                  + ", ".join(f"[green]{s.name}[/green]" for s in dests))
    return dests


def select_pair(title: str = "Select source site") -> Optional[tuple]:
    """Select a source and one or more destinations."""
    source = select_site(title)
    if not source:
        return None
    destinations = select_destinations(source)
    if not destinations:
        return None
    return source, destinations


def _run_per_destination(source: Site, destinations: List[Site], action, label: str) -> None:
    """Run a callable(source, dest) for each destination, isolating failures."""
    succeeded, failed = [], []
    for dest in destinations:
        console.print(f"\n[bold]── {label}: {source.name} → {dest.name} ({dest.domain}) ──[/bold]")
        try:
            result = action(source, dest)
            if isinstance(result, dict) and result.get("error"):
                raise RuntimeError(str(result["error"]))
            succeeded.append(dest.name)
        except Exception as e:
            failed.append((dest.name, str(e)))
            console.print(f"[red]❌ {dest.name}: {str(e)}[/red]")
    if len(destinations) > 1:
        table = Table(title=f"{label} summary")
        table.add_column("Destination", style="cyan")
        table.add_column("Result", style="green")
        for name in succeeded:
            table.add_row(name, "[green]done[/green]")
        for name, err in failed:
            table.add_row(name, f"[red]failed: {err}[/red]")
        console.print(table)


# ---------------------------------------------------------------------------
# Site management handlers
# ---------------------------------------------------------------------------

def sites_list():
    """List configured sites and test their connectivity."""
    sites = _sites_db().list()
    if not sites:
        console.print("[yellow]No sites configured yet.[/yellow]")
        return
    console.print(_site_choices_table(sites, "Configured sites"))
    console.print("\n[cyan]Testing connections...[/cyan]")
    table = Table(title="Connectivity")
    table.add_column("Site", style="cyan")
    table.add_column("Domain", style="green")
    table.add_column("Status")
    for site in sites:
        try:
            ok = WooCommerceClient(site).test_connection()
            status = "[green]connected[/green]" if ok else "[red]failed[/red]"
        except Exception as e:
            status = f"[red]error: {e}[/red]"
        table.add_row(site.name, site.domain, status)
    console.print(table)


def sites_add():
    """Add a site to the database."""
    try:
        name = console.input("  Site name (e.g. mrkhareji): ").strip()
        domain = console.input("  Domain (e.g. https://mrkhareji.ir): ").strip()
        key = console.input("  Consumer key: ").strip()
        secret = console.input("  Consumer secret: ").strip()
    except (EOFError, KeyboardInterrupt):
        console.print("\n[yellow]Cancelled.[/yellow]")
        return
    try:
        site = _sites_db().add(name, domain, key, secret)
        console.print(f"[green]✓ Added[/green] {site.name} ({site.domain}) with id {site.id}")
    except SiteError as e:
        console.print(f"[red]❌ {e}[/red]")


def sites_update():
    """Update a site."""
    source = select_site("Select site to update")
    if not source:
        return
    console.print("  [dim]Leave blank to keep the current value.[/dim]")
    try:
        name = console.input(f"  New name [{source.name}]: ").strip() or None
        domain = console.input(f"  New domain [{source.domain}]: ").strip() or None
        key = console.input("  New consumer key: ").strip() or None
        secret = console.input("  New consumer secret: ").strip() or None
    except (EOFError, KeyboardInterrupt):
        console.print("\n[yellow]Cancelled.[/yellow]")
        return
    try:
        updated = _sites_db().update(source.id, name, domain, key, secret)
        console.print(f"[green]✓ Updated[/green] {updated.name} ({updated.domain})")
    except SiteError as e:
        console.print(f"[red]❌ {e}[/red]")


def sites_remove():
    """Remove a site from the database."""
    site = select_site("Select site to remove")
    if not site:
        return
    if not confirm_action(f"Remove {site.label} from the database?"):
        console.print("[yellow]Cancelled.[/yellow]")
        return
    _sites_db().remove(site.id)
    console.print(f"[green]✓ Removed[/green] {site.name}")


def sites_import_env():
    """Import sites from legacy .env variables."""
    if not DEFAULT_ENV_PATH.exists():
        console.print(f"[yellow].env not found at {DEFAULT_ENV_PATH}[/yellow]")
        return
    added = _sites_db().import_from_env(DEFAULT_ENV_PATH)
    if not added:
        console.print("[yellow]No new sites were imported (domains already configured or .env is empty).[/yellow]")
        return
    for site in added:
        console.print(f"[green]✓ Imported[/green] {site.name} ({site.domain})")


def sites_menu():
    """Site management sub-menu."""
    run_menu("Manage Sites", [
        ("List / Test Sites", sites_list),
        ("Add Site", sites_add),
        ("Update Site", sites_update),
        ("Remove Site", sites_remove),
        ("Import Sites from .env", sites_import_env),
    ])


# ---------------------------------------------------------------------------
# Category handlers
# ---------------------------------------------------------------------------

def category_compare():
    """Compare categories between a source site and one or more destinations."""
    pair = select_pair("Select SOURCE site for category comparison")
    if not pair:
        return
    source, dests = pair
    try:
        console.print("[cyan]Fetching categories...[/cyan]")
        source_cats = WooCommerceClient(source).get_all_categories()
        for dest in dests:
            console.print(f"\n[bold]Comparing {source.name} → {dest.name}[/bold]")
            sync_tool = CategorySync(source, dest)
            dest_cats = sync_tool.destination_client.get_all_categories()
            sync_tool.display_comparison(sync_tool.compare_categories(source_cats, dest_cats))
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")


def category_sync(dry_run: bool, update_existing: bool):
    """Run category sync, asking for confirmation when making real changes."""
    action = "preview (dry run)" if dry_run else ("sync with updates" if update_existing else "sync (create new only)")
    pair = select_pair("Select SOURCE site for category sync")
    if not pair:
        return
    source, dests = pair
    console.print(f"[cyan]You are about to run a category {action}.[/cyan]")
    if not dry_run:
        names = ", ".join(d.name for d in dests)
        if not confirm_action(f"This will modify: {names}. Continue?"):
            console.print("[yellow]Cancelled.[/yellow]")
            return
    _run_per_destination(
        source, dests,
        lambda s, d: CategorySync(s, d).sync_categories(dry_run=dry_run, update_existing=update_existing),
        "Category sync",
    )


def category_menu():
    """Category sync sub-menu."""
    run_menu("Category Sync Menu", [
        ("Compare Categories", category_compare),
        ("Preview Sync (Dry Run)", lambda: category_sync(dry_run=True, update_existing=False)),
        ("Sync Categories (Create New)", lambda: category_sync(dry_run=False, update_existing=False)),
        ("Sync Categories (Create + Update Existing)", lambda: category_sync(dry_run=False, update_existing=True)),
    ])


# ---------------------------------------------------------------------------
# Product handlers
# ---------------------------------------------------------------------------

def product_compare():
    """Compare products between a source site and one or more destinations."""
    pair = select_pair("Select SOURCE site for product comparison")
    if not pair:
        return
    source, dests = pair
    try:
        console.print("[cyan]Fetching products...[/cyan]")
        source_prods = WooCommerceClient(source).get_all_products()
        for dest in dests:
            console.print(f"\n[bold]Comparing {source.name} → {dest.name}[/bold]")
            sync_tool = ProductSync(source, dest)
            dest_prods = sync_tool.destination_client.get_all_products()
            sync_tool.display_comparison(sync_tool.compare_products(source_prods, dest_prods))
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")


def _ask_price_offset(helper: ProductSync, destination: Optional[Site] = None) -> str:
    """Ask for one destination's price offset, validated, returning the raw expression."""
    if destination is not None:
        console.print(
            f"\n  [cyan]Price offset for {destination.name}[/cyan] [dim]({destination.domain})[/dim]"
        )
    else:
        console.print("\n  [cyan]Price offset[/cyan]")
    console.print(
        "  [dim](-15% = percent decrease, +20000 = static increase, 0 = keep as-is)[/dim]"
    )
    while True:
        try:
            raw = console.input("  Enter price offset [bold](default: 0):[/bold] ").strip() or "0"
        except (EOFError, KeyboardInterrupt):
            return "0"
        try:
            helper.parse_price_offset(raw)
            return raw
        except ValueError as e:
            console.print(f"[red]  {e}[/red]")


def _ask_price_offsets(helper: ProductSync, destinations: List[Site]) -> dict:
    """Ask for a price offset for each destination; returns {site_id: raw offset}."""
    if len(destinations) > 1:
        console.print("  [dim]Each destination can have its own price offset.[/dim]")
    return {dest.id: _ask_price_offset(helper, dest) for dest in destinations}


def _collect_product_sync_options(source: Site, destinations: List[Site],
                                  dry_run: bool, price_stock_only: bool) -> tuple:
    """Collect product-sync options once for all selected destinations."""
    helper = ProductSync(source)  # destination client resolved lazily

    if dry_run:
        sync_price, sync_stock = True, True
        uuid_matching, remove_orphans = True, True
    elif price_stock_only:
        sync_price, sync_stock = True, True
        uuid_matching = ProductSync.prompt_yes_no(
            "Assign UUIDs to source products missing one (for accurate product matching)?",
            default_yes=True,
        )
        remove_orphans = False
    else:
        sync_price = ProductSync.prompt_yes_no("Sync product prices from source to destination?")
        sync_stock = ProductSync.prompt_yes_no(
            "Sync product stock status and quantity from source to destination?",
            default_yes=True,
        )
        uuid_matching = ProductSync.prompt_yes_no(
            "Assign UUIDs to source products missing one (for accurate product matching)?",
            default_yes=True,
        )
        remove_orphans = ProductSync.prompt_yes_no(
            "Remove products on the destination that don't exist on the source?"
        )

    if sync_price:
        price_offsets = _ask_price_offsets(helper, destinations)
    else:
        price_offsets = {dest.id: "0" for dest in destinations}
    return sync_price, sync_stock, price_offsets, uuid_matching, remove_orphans


def product_sync(dry_run: bool, update_existing: bool, price_stock_only: bool = False):
    """Run product sync, asking for confirmation when making real changes."""
    if price_stock_only:
        action = "price + stock preview (dry run)" if dry_run else "price + stock only sync"
    else:
        action = "preview (dry run)" if dry_run else ("sync with updates" if update_existing else "sync (create new only)")
    pair = select_pair("Select SOURCE site for product sync")
    if not pair:
        return
    source, dests = pair
    console.print(f"[cyan]You are about to run a product {action}.[/cyan]")
    if not price_stock_only:
        console.print("[dim]This will also ensure categories are synced first so products map correctly.[/dim]")
    else:
        console.print("[dim]Only prices and stock of existing products will be updated - nothing else is touched.[/dim]")

    sync_price, sync_stock, price_offsets, uuid_matching, remove_orphans = (
        _collect_product_sync_options(source, dests, dry_run, price_stock_only)
    )

    if not dry_run:
        names = ", ".join(d.name for d in dests)
        if not confirm_action(
            f"This will modify: {names} (source may be tagged with UUIDs). Continue?"
        ):
            console.print("[yellow]Cancelled.[/yellow]")
            return
    _run_per_destination(
        source, dests,
        lambda s, d: ProductSync(s, d).sync_products(
            dry_run=dry_run,
            update_existing=update_existing,
            sync_price=sync_price,
            sync_stock=sync_stock,
            price_offset=price_offsets.get(d.id, "0"),
            price_stock_only=price_stock_only,
            uuid_matching=uuid_matching,
            remove_orphans=remove_orphans,
        ),
        "Product sync",
    )


def product_menu():
    """Product sync sub-menu."""
    run_menu("Product Sync Menu", [
        ("Compare Products", product_compare),
        ("Preview Sync (Dry Run)", lambda: product_sync(dry_run=True, update_existing=False)),
        ("Sync Products (Create New)", lambda: product_sync(dry_run=False, update_existing=False)),
        ("Sync Products (Create + Update Existing)", lambda: product_sync(dry_run=False, update_existing=True)),
        ("Sync Prices + Stock Only", lambda: product_sync(dry_run=False, update_existing=True, price_stock_only=True)),
    ])


# ---------------------------------------------------------------------------
# Taxonomy mirror handlers
# ---------------------------------------------------------------------------

def _mirror_call(label: str, fn, confirm_message: Optional[str] = None):
    pair = select_pair(f"Select SOURCE site for {label}")
    if not pair:
        return
    source, dests = pair
    if confirm_message and not confirm_action(confirm_message):
        console.print("[yellow]Cancelled.[/yellow]")
        return
    try:
        from taxonomy_mirror import TaxonomyMirror
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")
        return
    _run_per_destination(
        source, dests,
        lambda s, d: fn(TaxonomyMirror(s, d)),
        label,
    )


def mirror_preview():
    """Preview mirroring the source taxonomy onto selected destinations (no writes)."""
    _mirror_call("taxonomy mirror preview", lambda m: m.preview())


def mirror_apply():
    """Apply category names, slugs and parents to selected destinations."""
    console.print("[cyan]This mirrors the source category names, slugs and parents onto the selected destinations.[/cyan]")
    console.print("[dim]Destination-only categories are never modified.[/dim]")
    _mirror_call(
        "taxonomy mirror apply",
        lambda m: m.apply_structure(),
        "This will modify the destination taxonomy. Continue?",
    )


def mirror_cleanup():
    """Remove legacy destination categories that no longer exist on the source."""
    console.print("[cyan]This removes legacy categories on the selected destinations that no longer exist on the source.[/cyan]")
    console.print("[dim]Merged categories move their products to the target first; "
                  "non-empty delete-only categories are skipped and reported.[/dim]")
    _mirror_call(
        "taxonomy mirror cleanup",
        lambda m: m.cleanup_legacy(),
        "This will DELETE categories on the destination site(s). Continue?",
    )


def taxonomy_menu():
    """Taxonomy mirror sub-menu."""
    run_menu("Taxonomy Mirror", [
        ("Preview Mirror (Dry Run)", mirror_preview),
        ("Apply Structure (Names, Slugs, Parents)", mirror_apply),
        ("Remove Legacy Categories (Safe)", mirror_cleanup),
    ])


# ---------------------------------------------------------------------------
# Full sync handlers
# ---------------------------------------------------------------------------

def _full_sync_options(source: Site, destinations: List[Site]) -> tuple:
    """Collect the options used by both full sync preview and run."""
    helper = ProductSync(source)
    price_offsets = _ask_price_offsets(helper, destinations)

    remove_orphans = confirm_action("Delete destination products that do not exist on the source?")

    try:
        answer = console.input(
            "  Assign sync UUIDs to source products missing one? (Y/n): "
        ).strip().lower()
    except (EOFError, KeyboardInterrupt):
        answer = "y"

    return price_offsets, remove_orphans, answer not in ("n", "no")


def full_sync_preview():
    """Preview the complete synchronization to the selected destinations."""
    pair = select_pair("Select SOURCE site for full sync preview")
    if not pair:
        return
    source, dests = pair
    price_offsets, remove_orphans, uuid_matching = _full_sync_options(source, dests)
    try:
        from full_sync import FullSync
        FullSync(source, dests).preview(price_offsets=price_offsets,
                                        remove_orphans=remove_orphans,
                                        uuid_matching=uuid_matching)
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")


def full_sync_run():
    """Run taxonomy mirror, product sync and legacy cleanup in order."""
    pair = select_pair("Select SOURCE site for full sync")
    if not pair:
        return
    source, dests = pair
    price_offsets, remove_orphans, uuid_matching = _full_sync_options(source, dests)
    names = ", ".join(d.name for d in dests)
    console.print(f"[cyan]This mirrors the taxonomy, syncs products/prices/stock and "
                  f"removes legacy categories on: {names}.[/cyan]")
    if not confirm_action(f"This will modify {names}. Continue?"):
        console.print("[yellow]Cancelled.[/yellow]")
        return
    try:
        from full_sync import FullSync
        FullSync(source, dests).run(price_offsets=price_offsets,
                                    remove_orphans=remove_orphans,
                                    uuid_matching=uuid_matching)
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")


def full_sync_menu():
    """Full sync sub-menu."""
    run_menu("Full Sync", [
        ("Preview Full Sync (Dry Run)", full_sync_preview),
        ("Run Full Sync", full_sync_run),
    ])


# ---------------------------------------------------------------------------
# Export handlers
# ---------------------------------------------------------------------------

def export_categories():
    """Export categories from a selected site to a JSON file."""
    source = select_site("Select SOURCE site to export categories from")
    if not source:
        return
    filename = get_filename("Export categories to file?", f"{source.name}_categories.json")
    try:
        CategorySync(source).export_categories(filename)
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")


def export_products():
    """Export products from a selected site to a JSON file."""
    source = select_site("Select SOURCE site to export products from")
    if not source:
        return
    filename = get_filename("Export products to file?", f"{source.name}_products.json")
    try:
        ProductSync(source).export_products(filename)
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")


def export_menu():
    """Export sub-menu."""
    run_menu("Export Menu", [
        ("Export Categories", export_categories),
        ("Export Products", export_products),
    ])


# ---------------------------------------------------------------------------
# Info handler
# ---------------------------------------------------------------------------

def site_info():
    """Show information about configured sites (kept as an alias)."""
    sites_list()


# ---------------------------------------------------------------------------
# Main menu
# ---------------------------------------------------------------------------

def main_menu():
    """Root menu."""
    run_menu("Main Menu", [
        ("Category Sync", category_menu),
        ("Product Sync", product_menu),
        ("Full Sync", full_sync_menu),
        ("Taxonomy Mirror", taxonomy_menu),
        ("Manage Sites", sites_menu),
        ("Export Data", export_menu),
        ("Exit", lambda: sys.exit(0)),
    ])


if __name__ == '__main__':
    try:
        main_menu()
    except KeyboardInterrupt:
        console.print("\n[yellow]Goodbye![/yellow]")
