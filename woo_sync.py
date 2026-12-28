#!/usr/bin/env python3
"""
WooCommerce Sync Suite - Interactive CLI
Move products and categories between WooCommerce sites.

Sites are stored in sites.db (manage them with sites_cli.py or the Manage Sites
menu). Any configured site can be the source and one or more sites can be
selected as destinations.
"""
import json
import sys
from typing import List, Optional

import click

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
        name = console.input("  Site name (e.g. shop1): ").strip()
        domain = console.input("  Domain (e.g. https://shop1.example.com): ").strip()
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


# ---------------------------------------------------------------------------
# Non-interactive CLI (all menu actions as terminal commands)
# ---------------------------------------------------------------------------
# Machine-friendly conventions:
#   * exit code 0 = success, 1 = operation failed, 2 = usage/confirmation error
#   * --json prints a single JSON document to stdout; all human logs go to stderr
#   * commands that modify sites require --yes (never prompt)

def _configure_output(as_json: bool) -> None:
    """In --json mode route all rich output to stderr so stdout is pure JSON."""
    if not as_json:
        return
    global console
    import category_sync as _category_sync
    import full_sync as _full_sync
    import product_sync as _product_sync
    import taxonomy_mirror as _taxonomy_mirror

    stderr_console = Console(stderr=True)
    console = stderr_console
    for module in (_category_sync, _product_sync, _taxonomy_mirror, _full_sync):
        module.console = stderr_console


def _run_cli(as_json: bool, fn) -> None:
    """Run a CLI action, print JSON when requested, and map failures to exit codes."""
    _configure_output(as_json)
    try:
        data = fn()
    except (click.ClickException, click.UsageError, SystemExit):
        raise
    except Exception as exc:
        if as_json:
            click.echo(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, default=str))
        else:
            console.print(f"[red]❌ Error: {exc}[/red]")
        raise SystemExit(1)

    failed = data.get("failed") if isinstance(data, dict) else None
    ok = not failed
    if as_json:
        payload = {"ok": ok}
        payload.update(data if isinstance(data, dict) else {"result": data})
        click.echo(json.dumps(payload, ensure_ascii=False, default=str, indent=2))
    if not ok:
        raise SystemExit(1)
    return data


def _require_yes(yes: bool, what: str) -> None:
    if not yes:
        raise click.UsageError(f"'{what}' modifies sites; re-run with --yes to confirm.")


def _parse_site_tokens(tokens) -> List[str]:
    parts: List[str] = []
    for token in tokens or ():
        for part in str(token).split(","):
            part = part.strip()
            if part:
                parts.append(part)
    return parts


def _resolve_pair(source_ref: str, dest_tokens) -> tuple:
    """Resolve a source site and one or more destination sites from CLI args."""
    db = _sites_db()
    source = db.require(source_ref)
    dests: List[Site] = []
    seen = set()
    for token in _parse_site_tokens(dest_tokens):
        if token.lower() in ("all", "*"):
            candidates = [s for s in db.list() if s.id != source.id]
        else:
            candidates = [db.require(token)]
        for site in candidates:
            if site.id == source.id:
                raise click.UsageError(f"Destination '{site.name}' is the same as the source")
            if site.id not in seen:
                seen.add(site.id)
                dests.append(site)
    if not dests:
        raise click.UsageError("At least one destination is required (use -d NAME[,NAME...] or -d all)")
    return source, dests


def _parse_dest_offsets(entries) -> List[tuple]:
    parsed = []
    for entry in entries or ():
        if "=" not in entry:
            raise click.UsageError(f"Invalid --dest-offset '{entry}', expected DEST=OFFSET")
        key, value = entry.split("=", 1)
        key = key.strip()
        if not key:
            raise click.UsageError(f"Invalid --dest-offset '{entry}', expected DEST=OFFSET")
        try:
            ProductSync.parse_price_offset(value.strip())
        except ValueError as exc:
            raise click.UsageError(f"Invalid price offset for '{key}': {exc}")
        parsed.append((key, value.strip()))
    return parsed


def _resolve_offsets(source: Site, dests: List[Site], price_offset: str,
                     dest_offset_entries) -> dict:
    """Return {destination_site_id: raw offset expression} validated up front."""
    try:
        ProductSync.parse_price_offset(price_offset)
    except ValueError as exc:
        raise click.UsageError(f"Invalid --price-offset: {exc}")
    overrides = _parse_dest_offsets(dest_offset_entries)
    resolved = {}
    for dest in dests:
        value = price_offset
        keys = {dest.name.lower(), str(dest.id), dest.domain.lower()}
        for key, override in overrides:
            if key.lower() in keys:
                value = override
        resolved[dest.id] = value
    return resolved


def _execute_per_dest(source: Site, dests: List[Site], action, label: str) -> tuple:
    """Run action(dest) for each destination, isolating failures. Returns (results, failed)."""
    results = {}
    failed: List[str] = []
    for dest in dests:
        console.print(f"\n[bold]── {label}: {source.name} → {dest.name} ({dest.domain}) ──[/bold]")
        try:
            result = action(dest)
            if isinstance(result, dict) and result.get("error"):
                raise RuntimeError(str(result["error"]))
            results[dest.name] = result
        except Exception as exc:
            results[dest.name] = {"error": str(exc)}
            failed.append(dest.name)
            console.print(f"[red]❌ {dest.name}: {exc}[/red]")
    if len(dests) > 1:
        table = Table(title=f"{label} summary")
        table.add_column("Destination", style="cyan")
        table.add_column("Result", style="green")
        for name, result in results.items():
            if isinstance(result, dict) and result.get("error"):
                table.add_row(name, f"[red]failed: {result['error']}[/red]")
            else:
                table.add_row(name, "[green]done[/green]")
        console.print(table)
    return results, failed


def _cat_compare_summary(comparison: dict) -> dict:
    return {
        "total_source": comparison["total_source"],
        "total_destination": comparison["total_destination"],
        "to_create": [
            {"id": c.get("id"), "name": c.get("name"), "slug": c.get("slug"),
             "parent": c.get("parent", 0)}
            for c in comparison["to_create"]
        ],
        "existing": len(comparison["existing"]),
    }


def _cat_sync_summary(result: dict) -> dict:
    summary = {
        "created": len(result.get("created", [])),
        "updated": len(result.get("updated", [])),
        "errors": result.get("errors", []),
    }
    compared = result.get("compared")
    if isinstance(compared, dict):
        summary["compared"] = {
            "total_source": compared.get("total_source"),
            "total_destination": compared.get("total_destination"),
            "to_create_count": len(compared.get("to_create", [])),
            "to_create": [
                {"id": c.get("id"), "name": c.get("name"), "slug": c.get("slug")}
                for c in compared.get("to_create", [])
            ],
            "existing": len(compared.get("existing", [])),
        }
    return summary


def _prod_compare_summary(comparison: dict) -> dict:
    return {
        "total_source": comparison["total_source"],
        "total_destination": comparison["total_destination"],
        "matched_by_uuid": comparison.get("matched_by_uuid", 0),
        "to_create": [
            {"id": p.get("id"), "name": p.get("name"), "sku": p.get("sku")}
            for p in comparison["to_create"]
        ],
        "existing": len(comparison["existing"]),
        "to_delete": [
            {"id": p.get("id"), "name": p.get("name"), "sku": p.get("sku")}
            for p in comparison.get("to_delete", [])
        ],
    }


def _prod_sync_summary(result: dict) -> dict:
    summary = {
        "created": len(result.get("created", [])),
        "updated": len(result.get("updated", [])),
        "skipped": len(result.get("skipped", [])),
        "removed": len(result.get("removed", [])),
        "uuid_assigned": result.get("uuid_assigned", 0),
        "errors": result.get("errors", []),
    }
    compared = result.get("compared")
    if isinstance(compared, dict):
        summary["compared"] = {
            "total_source": compared.get("total_source"),
            "total_destination": compared.get("total_destination"),
            "matched_by_uuid": compared.get("matched_by_uuid"),
            "to_create_count": len(compared.get("to_create", [])),
            "to_create": [
                {"id": p.get("id"), "name": p.get("name"), "sku": p.get("sku")}
                for p in compared.get("to_create", [])
            ],
            "existing": len(compared.get("existing", [])),
            "to_delete_count": len(compared.get("to_delete", [])),
            "to_delete": [
                {"id": p.get("id"), "name": p.get("name"), "sku": p.get("sku")}
                for p in compared.get("to_delete", [])
            ],
        }
    return summary


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
def cli():
    """Non-interactive WooCommerce Sync Suite CLI.

    Run without arguments for the interactive menu. Sites are referenced by
    name, numeric ID, or domain. Modifying commands require --yes.
    """


# --- sites management -------------------------------------------------------

@cli.group()
def sites():
    """Manage sites stored in sites.db."""


@sites.command("list")
@click.option("--test", is_flag=True, help="Test connectivity to every site.")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def cli_sites_list(test, as_json):
    """List configured sites."""
    def run():
        db = _sites_db()
        sites_ = db.list()
        if not sites_:
            console.print("[yellow]No sites configured yet.[/yellow]")
            return {"sites": []}
        console.print(_site_choices_table(sites_, "Configured sites"))
        out = []
        for site in sites_:
            entry = {
                "id": site.id, "name": site.name, "domain": site.domain,
                "masked_key": site.masked_key(), "masked_secret": site.masked_secret(),
            }
            if test:
                try:
                    ok = WooCommerceClient(site).test_connection()
                    entry["connected"] = bool(ok)
                    entry["status"] = "connected" if ok else "failed"
                except Exception as exc:
                    entry["connected"] = False
                    entry["status"] = f"error: {exc}"
                console.print(f"  {site.name}: {entry['status']}")
            out.append(entry)
        return {"sites": out}

    _run_cli(as_json, run)


@sites.command("add")
@click.argument("name")
@click.option("--domain", required=True, help="Site base URL, e.g. https://example.com")
@click.option("--key", "consumer_key", required=True, help="WooCommerce consumer key")
@click.option("--secret", "consumer_secret", required=True, help="WooCommerce consumer secret")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def cli_sites_add(name, domain, consumer_key, consumer_secret, as_json):
    """Add a site to the database."""
    def run():
        site = _sites_db().add(name, domain, consumer_key, consumer_secret)
        console.print(f"[green]✓ Added[/green] {site.name} ({site.domain}) with id {site.id}")
        return {"site": {"id": site.id, "name": site.name, "domain": site.domain}}

    _run_cli(as_json, run)


@sites.command("update")
@click.argument("name")
@click.option("--name", "new_name", default=None, help="New site name")
@click.option("--domain", default=None, help="New domain")
@click.option("--key", "consumer_key", default=None, help="New consumer key")
@click.option("--secret", "consumer_secret", default=None, help="New consumer secret")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def cli_sites_update(name, new_name, domain, consumer_key, consumer_secret, as_json):
    """Update an existing site (blank options keep current values)."""
    def run():
        site = _sites_db().update(name, new_name, domain, consumer_key, consumer_secret)
        console.print(f"[green]✓ Updated[/green] {site.name} ({site.domain})")
        return {"site": {"id": site.id, "name": site.name, "domain": site.domain}}

    _run_cli(as_json, run)


@sites.command("remove")
@click.argument("name")
@click.option("--yes", is_flag=True, help="Confirm removal (required).")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def cli_sites_remove(name, yes, as_json):
    """Remove a site from the database."""
    def run():
        _require_yes(yes, "sites remove")
        site = _sites_db().remove(name)
        console.print(f"[green]✓ Removed[/green] {site.name}")
        return {"removed": {"id": site.id, "name": site.name, "domain": site.domain}}

    _run_cli(as_json, run)


@sites.command("test")
@click.argument("name", required=False)
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def cli_sites_test(name, as_json):
    """Test API connectivity for one or all sites."""
    def run():
        db = _sites_db()
        sites_ = [db.require(name)] if name else db.list()
        out = {}
        for site in sites_:
            try:
                ok = WooCommerceClient(site).test_connection()
                status = "connected" if ok else "failed"
            except Exception as exc:
                ok = False
                status = f"error: {exc}"
            console.print(f"  {site.name} ({site.domain}): {status}")
            out[site.name] = {"connected": bool(ok), "status": status}
        failed_names = [n for n, v in out.items() if not v["connected"]]
        return {"sites": out, "failed": failed_names}

    _run_cli(as_json, run)


@sites.command("import-env")
@click.option("--file", "env_file", type=click.Path(exists=True, dir_okay=False), default=None,
              help="Path to a .env file (default: project .env)")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def cli_sites_import_env(env_file, as_json):
    """Import sites from a legacy .env file."""
    def run():
        path = env_file or DEFAULT_ENV_PATH
        if not path.exists():
            raise FileNotFoundError(f".env not found at {path}")
        added = _sites_db().import_from_env(path)
        for site in added:
            console.print(f"[green]✓ Imported[/green] {site.name} ({site.domain})")
        if not added:
            console.print("[yellow]No new sites were imported.[/yellow]")
        return {"imported": [{"id": s.id, "name": s.name, "domain": s.domain} for s in added]}

    _run_cli(as_json, run)


# --- categories -------------------------------------------------------------

@cli.group()
def categories():
    """Category comparison and sync."""


@categories.command("compare")
@click.option("-s", "--source", required=True, help="Source site name, ID or domain.")
@click.option("-d", "--dest", "dests", required=True, multiple=True,
              help="Destination site(s); repeat or comma-separate, or 'all'.")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def cli_categories_compare(source, dests, as_json):
    """Compare categories between source and destination(s)."""
    def run():
        src, targets = _resolve_pair(source, dests)
        console.print("[cyan]Fetching categories...[/cyan]")
        source_cats = WooCommerceClient(src).get_all_categories()
        results, failed = _execute_per_dest(
            src, targets,
            lambda d: _cat_compare_summary(_compare_and_display_categories(src, source_cats, d)),
            "Category compare",
        )
        return {"source": src.name, "destinations": results, "failed": failed}

    _run_cli(as_json, run)


def _compare_and_display_categories(source: Site, source_cats, dest: Site) -> dict:
    sync_tool = CategorySync(source, dest)
    dest_cats = sync_tool.destination_client.get_all_categories()
    comparison = sync_tool.compare_categories(source_cats, dest_cats)
    sync_tool.display_comparison(comparison)
    return comparison


@categories.command("preview")
@click.option("-s", "--source", required=True, help="Source site name, ID or domain.")
@click.option("-d", "--dest", "dests", required=True, multiple=True,
              help="Destination site(s); repeat or comma-separate, or 'all'.")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def cli_categories_preview(source, dests, as_json):
    """Preview a category sync (dry run, no changes written)."""
    def run():
        src, targets = _resolve_pair(source, dests)
        results, failed = _execute_per_dest(
            src, targets,
            lambda d: _cat_sync_summary(CategorySync(src, d).sync_categories(
                dry_run=True, update_existing=False)),
            "Category sync preview",
        )
        return {"source": src.name, "destinations": results, "failed": failed}

    _run_cli(as_json, run)


@categories.command("sync")
@click.option("-s", "--source", required=True, help="Source site name, ID or domain.")
@click.option("-d", "--dest", "dests", required=True, multiple=True,
              help="Destination site(s); repeat or comma-separate, or 'all'.")
@click.option("--update", "update_existing", is_flag=True,
              help="Also update existing categories (default: create new only).")
@click.option("--yes", is_flag=True, help="Confirm modification of destinations (required).")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def cli_categories_sync(source, dests, update_existing, yes, as_json):
    """Create (and optionally update) categories on destination(s)."""
    def run():
        _require_yes(yes, "categories sync")
        src, targets = _resolve_pair(source, dests)
        results, failed = _execute_per_dest(
            src, targets,
            lambda d: _cat_sync_summary(CategorySync(src, d).sync_categories(
                dry_run=False, update_existing=update_existing)),
            "Category sync",
        )
        return {"source": src.name, "destinations": results, "failed": failed}

    _run_cli(as_json, run)


# --- products ---------------------------------------------------------------

@cli.group()
def products():
    """Product comparison and sync."""


@products.command("compare")
@click.option("-s", "--source", required=True, help="Source site name, ID or domain.")
@click.option("-d", "--dest", "dests", required=True, multiple=True,
              help="Destination site(s); repeat or comma-separate, or 'all'.")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def cli_products_compare(source, dests, as_json):
    """Compare products between source and destination(s)."""
    def run():
        src, targets = _resolve_pair(source, dests)
        console.print("[cyan]Fetching products...[/cyan]")
        source_prods = WooCommerceClient(src).get_all_products()
        results, failed = _execute_per_dest(
            src, targets,
            lambda d: _prod_compare_summary(_compare_and_display_products(src, source_prods, d)),
            "Product compare",
        )
        return {"source": src.name, "destinations": results, "failed": failed}

    _run_cli(as_json, run)


def _compare_and_display_products(source: Site, source_prods, dest: Site) -> dict:
    sync_tool = ProductSync(source, dest)
    dest_prods = sync_tool.destination_client.get_all_products()
    comparison = sync_tool.compare_products(source_prods, dest_prods)
    sync_tool.display_comparison(comparison)
    return comparison


@products.command("preview")
@click.option("-s", "--source", required=True, help="Source site name, ID or domain.")
@click.option("-d", "--dest", "dests", required=True, multiple=True,
              help="Destination site(s); repeat or comma-separate, or 'all'.")
@click.option("--price-offset", default="0", show_default=True,
              help="Offset applied to every destination, e.g. -15% or +20000.")
@click.option("--dest-offset", "dest_offsets", multiple=True,
              help="Per-destination override, e.g. shop2=-15%. Repeatable.")
@click.option("--remove-orphans/--keep-orphans", default=True, show_default=True,
              help="Include destination-only products in the preview.")
@click.option("--uuid-matching/--no-uuid-matching", default=True, show_default=True,
              help="Tag source products with sync UUIDs when missing.")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def cli_products_preview(source, dests, price_offset, dest_offsets,
                         remove_orphans, uuid_matching, as_json):
    """Preview a product sync (dry run, no changes written)."""
    def run():
        src, targets = _resolve_pair(source, dests)
        offsets = _resolve_offsets(src, targets, price_offset, dest_offsets)
        results, failed = _execute_per_dest(
            src, targets,
            lambda d: _prod_sync_summary(ProductSync(src, d).sync_products(
                dry_run=True, update_existing=False, sync_price=True, sync_stock=True,
                price_offset=offsets[d.id], uuid_matching=uuid_matching,
                remove_orphans=remove_orphans)),
            "Product sync preview",
        )
        return {"source": src.name, "destinations": results, "failed": failed,
                "price_offsets": {str(k): v for k, v in offsets.items()}}

    _run_cli(as_json, run)


@products.command("sync")
@click.option("-s", "--source", required=True, help="Source site name, ID or domain.")
@click.option("-d", "--dest", "dests", required=True, multiple=True,
              help="Destination site(s); repeat or comma-separate, or 'all'.")
@click.option("--update", "update_existing", is_flag=True,
              help="Also update existing products (default: create new only).")
@click.option("--sync-price/--no-sync-price", default=True, show_default=True,
              help="Sync product prices.")
@click.option("--sync-stock/--no-sync-stock", default=True, show_default=True,
              help="Sync product stock status and quantity.")
@click.option("--uuid-matching/--no-uuid-matching", default=True, show_default=True,
              help="Tag source products with sync UUIDs when missing.")
@click.option("--remove-orphans/--keep-orphans", default=False, show_default=True,
              help="Delete destination products missing from the source.")
@click.option("--price-offset", default="0", show_default=True,
              help="Offset applied to every destination, e.g. -15% or +20000.")
@click.option("--dest-offset", "dest_offsets", multiple=True,
              help="Per-destination override, e.g. shop2=-15%. Repeatable.")
@click.option("--yes", is_flag=True, help="Confirm modification of destinations (required).")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def cli_products_sync(source, dests, update_existing, sync_price, sync_stock,
                      uuid_matching, remove_orphans, price_offset, dest_offsets,
                      yes, as_json):
    """Sync products from source to destination(s)."""
    def run():
        _require_yes(yes, "products sync")
        src, targets = _resolve_pair(source, dests)
        offsets = _resolve_offsets(src, targets, price_offset, dest_offsets)
        results, failed = _execute_per_dest(
            src, targets,
            lambda d: _prod_sync_summary(ProductSync(src, d).sync_products(
                dry_run=False, update_existing=update_existing,
                sync_price=sync_price, sync_stock=sync_stock,
                price_offset=offsets[d.id], uuid_matching=uuid_matching,
                remove_orphans=remove_orphans)),
            "Product sync",
        )
        return {"source": src.name, "destinations": results, "failed": failed,
                "price_offsets": {str(k): v for k, v in offsets.items()}}

    _run_cli(as_json, run)


@products.command("price-stock")
@click.option("-s", "--source", required=True, help="Source site name, ID or domain.")
@click.option("-d", "--dest", "dests", required=True, multiple=True,
              help="Destination site(s); repeat or comma-separate, or 'all'.")
@click.option("--uuid-matching/--no-uuid-matching", default=True, show_default=True,
              help="Tag source products with sync UUIDs when missing.")
@click.option("--price-offset", default="0", show_default=True,
              help="Offset applied to every destination, e.g. -15% or +20000.")
@click.option("--dest-offset", "dest_offsets", multiple=True,
              help="Per-destination override, e.g. shop2=-15%. Repeatable.")
@click.option("--yes", is_flag=True, help="Confirm modification of destinations (required).")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def cli_products_price_stock(source, dests, uuid_matching, price_offset,
                             dest_offsets, yes, as_json):
    """Sync only prices and stock of existing products (nothing else touched)."""
    def run():
        _require_yes(yes, "products price-stock")
        src, targets = _resolve_pair(source, dests)
        offsets = _resolve_offsets(src, targets, price_offset, dest_offsets)
        results, failed = _execute_per_dest(
            src, targets,
            lambda d: _prod_sync_summary(ProductSync(src, d).sync_products(
                dry_run=False, update_existing=True, sync_price=True, sync_stock=True,
                price_offset=offsets[d.id], price_stock_only=True,
                uuid_matching=uuid_matching, remove_orphans=False)),
            "Price + stock sync",
        )
        return {"source": src.name, "destinations": results, "failed": failed,
                "price_offsets": {str(k): v for k, v in offsets.items()}}

    _run_cli(as_json, run)


# --- taxonomy mirror --------------------------------------------------------

@cli.group()
def mirror():
    """Taxonomy mirror (names, slugs, parents, legacy cleanup)."""


@mirror.command("preview")
@click.option("-s", "--source", required=True, help="Source site name, ID or domain.")
@click.option("-d", "--dest", "dests", required=True, multiple=True,
              help="Destination site(s); repeat or comma-separate, or 'all'.")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def cli_mirror_preview(source, dests, as_json):
    """Preview mirroring the source taxonomy (no writes)."""
    def run():
        from taxonomy_mirror import TaxonomyMirror
        src, targets = _resolve_pair(source, dests)
        results, failed = _execute_per_dest(
            src, targets,
            lambda d: _mirror_do(TaxonomyMirror(src, d), "preview"),
            "Taxonomy mirror preview",
        )
        return {"source": src.name, "destinations": results, "failed": failed}

    _run_cli(as_json, run)


def _mirror_do(mirror_obj, action: str) -> dict:
    if action == "preview":
        mirror_obj.preview()
    elif action == "apply":
        mirror_obj.apply_structure()
    elif action == "cleanup":
        mirror_obj.cleanup_legacy()
    else:
        raise ValueError(action)
    return {"status": action}


@mirror.command("apply")
@click.option("-s", "--source", required=True, help="Source site name, ID or domain.")
@click.option("-d", "--dest", "dests", required=True, multiple=True,
              help="Destination site(s); repeat or comma-separate, or 'all'.")
@click.option("--yes", is_flag=True, help="Confirm modification of destinations (required).")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def cli_mirror_apply(source, dests, yes, as_json):
    """Apply category names, slugs and parents to destination(s)."""
    def run():
        _require_yes(yes, "mirror apply")
        from taxonomy_mirror import TaxonomyMirror
        src, targets = _resolve_pair(source, dests)
        results, failed = _execute_per_dest(
            src, targets,
            lambda d: _mirror_do(TaxonomyMirror(src, d), "apply"),
            "Taxonomy mirror apply",
        )
        return {"source": src.name, "destinations": results, "failed": failed}

    _run_cli(as_json, run)


@mirror.command("cleanup")
@click.option("-s", "--source", required=True, help="Source site name, ID or domain.")
@click.option("-d", "--dest", "dests", required=True, multiple=True,
              help="Destination site(s); repeat or comma-separate, or 'all'.")
@click.option("--yes", is_flag=True, help="Confirm deletion on destinations (required).")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def cli_mirror_cleanup(source, dests, yes, as_json):
    """Remove legacy destination categories that no longer exist on the source."""
    def run():
        _require_yes(yes, "mirror cleanup")
        from taxonomy_mirror import TaxonomyMirror
        src, targets = _resolve_pair(source, dests)
        results, failed = _execute_per_dest(
            src, targets,
            lambda d: _mirror_do(TaxonomyMirror(src, d), "cleanup"),
            "Taxonomy mirror cleanup",
        )
        return {"source": src.name, "destinations": results, "failed": failed}

    _run_cli(as_json, run)


# --- full sync --------------------------------------------------------------

@cli.group("full-sync")
def full_sync_group():
    """One-shot full sync (mirror -> products -> cleanup -> verify)."""


@full_sync_group.command("preview")
@click.option("-s", "--source", required=True, help="Source site name, ID or domain.")
@click.option("-d", "--dest", "dests", required=True, multiple=True,
              help="Destination site(s); repeat or comma-separate, or 'all'.")
@click.option("--price-offset", default="0", show_default=True,
              help="Offset applied to every destination, e.g. -15% or +20000.")
@click.option("--dest-offset", "dest_offsets", multiple=True,
              help="Per-destination override, e.g. shop2=-15%. Repeatable.")
@click.option("--remove-orphans/--keep-orphans", default=False, show_default=True,
              help="Include deletion of destination-only products.")
@click.option("--uuid-matching/--no-uuid-matching", default=True, show_default=True,
              help="Tag source products with sync UUIDs when missing.")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def cli_full_sync_preview(source, dests, price_offset, dest_offsets,
                          remove_orphans, uuid_matching, as_json):
    """Preview the complete synchronization to destination(s)."""
    def run():
        from full_sync import FullSync
        src, targets = _resolve_pair(source, dests)
        offsets = _resolve_offsets(src, targets, price_offset, dest_offsets)
        outcome = FullSync(src, targets).preview(
            price_offsets={k: str(v) for k, v in offsets.items()},
            remove_orphans=remove_orphans,
            uuid_matching=uuid_matching,
        )
        return {
            "source": src.name,
            "succeeded": outcome.get("succeeded", []),
            "failed": [name for name, _ in outcome.get("failed", [])],
            "errors": {name: err for name, err in outcome.get("failed", [])},
            "price_offsets": {str(k): v for k, v in offsets.items()},
        }

    _run_cli(as_json, run)


@full_sync_group.command("run")
@click.option("-s", "--source", required=True, help="Source site name, ID or domain.")
@click.option("-d", "--dest", "dests", required=True, multiple=True,
              help="Destination site(s); repeat or comma-separate, or 'all'.")
@click.option("--price-offset", default="0", show_default=True,
              help="Offset applied to every destination, e.g. -15% or +20000.")
@click.option("--dest-offset", "dest_offsets", multiple=True,
              help="Per-destination override, e.g. shop2=-15%. Repeatable.")
@click.option("--remove-orphans/--keep-orphans", default=False, show_default=True,
              help="Delete destination products missing from the source.")
@click.option("--uuid-matching/--no-uuid-matching", default=True, show_default=True,
              help="Tag source products with sync UUIDs when missing.")
@click.option("--yes", is_flag=True, help="Confirm modification of destinations (required).")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def cli_full_sync_run(source, dests, price_offset, dest_offsets,
                      remove_orphans, uuid_matching, yes, as_json):
    """Run mirror, product sync, legacy cleanup and verification in order."""
    def run():
        _require_yes(yes, "full-sync run")
        from full_sync import FullSync
        src, targets = _resolve_pair(source, dests)
        offsets = _resolve_offsets(src, targets, price_offset, dest_offsets)
        outcome = FullSync(src, targets).run(
            price_offsets={k: str(v) for k, v in offsets.items()},
            remove_orphans=remove_orphans,
            uuid_matching=uuid_matching,
        )
        return {
            "source": src.name,
            "succeeded": outcome.get("succeeded", []),
            "failed": [name for name, _ in outcome.get("failed", [])],
            "errors": {name: err for name, err in outcome.get("failed", [])},
            "price_offsets": {str(k): v for k, v in offsets.items()},
        }

    _run_cli(as_json, run)


# --- export -----------------------------------------------------------------

@cli.group("export")
def export_group():
    """Export site data to JSON files."""


@export_group.command("categories")
@click.option("-s", "--source", required=True, help="Source site name, ID or domain.")
@click.option("-o", "--output", default=None,
              help="Output file (default: <site>_categories.json).")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def cli_export_categories(source, output, as_json):
    """Export categories from a site to a JSON file."""
    def run():
        from sites_db import resolve_site
        site = resolve_site(source)
        filename = output or f"{site.name}_categories.json"
        data = CategorySync(site).export_categories(filename)
        return {"source": site.name, "file": str(filename), "count": len(data)}

    _run_cli(as_json, run)


@export_group.command("products")
@click.option("-s", "--source", required=True, help="Source site name, ID or domain.")
@click.option("-o", "--output", default=None,
              help="Output file (default: <site>_products.json).")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def cli_export_products(source, output, as_json):
    """Export products from a site to a JSON file."""
    def run():
        from sites_db import resolve_site
        site = resolve_site(source)
        filename = output or f"{site.name}_products.json"
        data = ProductSync(site).export_products(filename)
        return {"source": site.name, "file": str(filename),
                "count": len(data) if isinstance(data, list) else None}

    _run_cli(as_json, run)


if __name__ == '__main__':
    if len(sys.argv) == 1:
        try:
            main_menu()
        except KeyboardInterrupt:
            console.print("\n[yellow]Goodbye![/yellow]")
    else:
        cli(prog_name="woo_sync.py")
