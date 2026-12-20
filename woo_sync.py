#!/usr/bin/env python3
"""
WooCommerce Sync Suite - Interactive CLI
Move products and categories between two WooCommerce sites.
"""
import sys
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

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
# Category handlers
# ---------------------------------------------------------------------------

def category_compare():
    """Compare categories between Site 1 and Site 2."""
    try:
        sync_tool = CategorySync()
        console.print("[cyan]Fetching categories...[/cyan]")
        source = sync_tool.source_client.get_all_categories()
        dest = sync_tool.destination_client.get_all_categories()
        sync_tool.display_comparison(sync_tool.compare_categories(source, dest))
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")


def category_sync(dry_run: bool, update_existing: bool):
    """Run category sync, asking for confirmation when making real changes."""
    action = "preview (dry run)" if dry_run else ("sync with updates" if update_existing else "sync (create new only)")
    console.print(f"[cyan]You are about to run a category {action}.[/cyan]")
    if not dry_run and not confirm_action("This will modify the destination site. Continue?"):
        console.print("[yellow]Cancelled.[/yellow]")
        return
    try:
        CategorySync().sync_categories(dry_run=dry_run, update_existing=update_existing)
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")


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
    """Compare products between Site 1 and Site 2."""
    try:
        sync_tool = ProductSync()
        console.print("[cyan]Fetching products...[/cyan]")
        source = sync_tool.source_client.get_all_products()
        dest = sync_tool.destination_client.get_all_products()
        sync_tool.display_comparison(sync_tool.compare_products(source, dest))
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")


def product_sync(dry_run: bool, update_existing: bool, price_stock_only: bool = False):
    """Run product sync, asking for confirmation when making real changes."""
    if price_stock_only:
        action = "price + stock preview (dry run)" if dry_run else "price + stock only sync"
    else:
        action = "preview (dry run)" if dry_run else ("sync with updates" if update_existing else "sync (create new only)")
    console.print(f"[cyan]You are about to run a product {action}.[/cyan]")
    if not price_stock_only:
        console.print("[dim]This will also ensure categories are synced first so products map correctly.[/dim]")
    else:
        console.print("[dim]Only prices and stock of existing products will be updated - nothing else is touched.[/dim]")
    if not dry_run and not confirm_action(
        "This will modify the destination site (source may be tagged with UUIDs). Continue?"
    ):
        console.print("[yellow]Cancelled.[/yellow]")
        return
    try:
        ProductSync().sync_products(
            dry_run=dry_run, update_existing=update_existing, price_stock_only=price_stock_only
        )
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")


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

def mirror_preview():
    """Preview mirroring Site 1's taxonomy onto Site 2 (no writes)."""
    try:
        from taxonomy_mirror import TaxonomyMirror
        TaxonomyMirror().preview()
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")


def mirror_apply():
    """Apply category names, slugs and parents from Site 1 to Site 2."""
    console.print("[cyan]This mirrors Site 1 category names, slugs and parents onto Site 2.[/cyan]")
    console.print("[dim]Destination-only categories are never modified.[/dim]")
    if not confirm_action("This will modify the DESTINATION site taxonomy. Continue?"):
        console.print("[yellow]Cancelled.[/yellow]")
        return
    try:
        from taxonomy_mirror import TaxonomyMirror
        TaxonomyMirror().apply_structure()
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")


def mirror_cleanup():
    """Remove legacy destination categories that no longer exist on Site 1."""
    console.print("[cyan]This removes legacy categories from Site 2 that no longer exist on Site 1.[/cyan]")
    console.print("[dim]Merged categories move their products to the target first; "
                  "non-empty delete-only categories are skipped and reported.[/dim]")
    if not confirm_action("This will DELETE categories on the DESTINATION site. Continue?"):
        console.print("[yellow]Cancelled.[/yellow]")
        return
    try:
        from taxonomy_mirror import TaxonomyMirror
        TaxonomyMirror().cleanup_legacy()
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")


def taxonomy_menu():
    """Taxonomy mirror sub-menu."""
    run_menu("Taxonomy Mirror (Site 1 → Site 2)", [
        ("Preview Mirror (Dry Run)", mirror_preview),
        ("Apply Structure (Names, Slugs, Parents)", mirror_apply),
        ("Remove Legacy Categories (Safe)", mirror_cleanup),
    ])


# ---------------------------------------------------------------------------
# Full sync handlers
# ---------------------------------------------------------------------------

def _full_sync_options():
    """Collect the non-interactive options used by both preview and run."""
    try:
        offset = console.input(
            "  Price offset for Site 2 (-15%, +20000, or 0 = same as source): "
        ).strip() or "0"
    except (EOFError, KeyboardInterrupt):
        offset = "0"

    remove_orphans = confirm_action("Delete Site 2 products that do not exist on Site 1?")

    try:
        answer = console.input(
            "  Assign sync UUIDs to Site 1 products missing one? (Y/n): "
        ).strip().lower()
    except (EOFError, KeyboardInterrupt):
        answer = "y"

    return offset, remove_orphans, answer not in ("n", "no")


def full_sync_preview():
    """Preview the complete Site 1 → Site 2 synchronization."""
    offset, remove_orphans, uuid_matching = _full_sync_options()
    try:
        from full_sync import FullSync
        FullSync().preview(price_offset=offset, remove_orphans=remove_orphans,
                           uuid_matching=uuid_matching)
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")


def full_sync_run():
    """Run taxonomy mirror, product sync and legacy cleanup in order."""
    offset, remove_orphans, uuid_matching = _full_sync_options()
    console.print("[cyan]This mirrors the taxonomy, syncs products/prices/stock and "
                  "removes legacy categories on Site 2.[/cyan]")
    if not confirm_action("This will modify the DESTINATION site. Continue?"):
        console.print("[yellow]Cancelled.[/yellow]")
        return
    try:
        from full_sync import FullSync
        FullSync().run(price_offset=offset, remove_orphans=remove_orphans,
                       uuid_matching=uuid_matching)
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")


def full_sync_menu():
    """Full sync sub-menu."""
    run_menu("Full Sync (Site 1 → Site 2)", [
        ("Preview Full Sync (Dry Run)", full_sync_preview),
        ("Run Full Sync", full_sync_run),
    ])


# ---------------------------------------------------------------------------
# Export handlers
# ---------------------------------------------------------------------------

def export_categories():
    """Export categories from Site 1 to a JSON file."""
    filename = get_filename("Export categories to file?", "categories_export.json")
    try:
        CategorySync().export_categories(filename)
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")


def export_products():
    """Export products from Site 1 to a JSON file."""
    filename = get_filename("Export products to file?", "products_export.json")
    try:
        ProductSync().export_products(filename)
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
    """Show information about configured sites."""
    console.print("[bold blue]WooCommerce Site Configuration[/bold blue]")

    try:
        client1 = WooCommerceClient(1)
        client2 = WooCommerceClient(2)

        table = Table(title="Site Information")
        table.add_column("Site", style="cyan")
        table.add_column("Domain", style="green")
        table.add_column("Status", style="yellow")

        status1 = "[green]Connected[/green]" if client1.test_connection() else "[red]Failed[/red]"
        status2 = "[green]Connected[/green]" if client2.test_connection() else "[red]Failed[/red]"

        table.add_row("Site 1 (Source)", client1.domain, status1)
        table.add_row("Site 2 (Destination)", client2.domain, status2)

        console.print(table)

    except ValueError as e:
        console.print(f"[red]❌ Configuration Error: {str(e)}[/red]")
        console.print("[yellow]Please check your .env file configuration[/yellow]")
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")


# ---------------------------------------------------------------------------
# Main menu
# ---------------------------------------------------------------------------

def main_menu():
    """Root menu."""
    run_menu("Main Menu", [
        ("Category Sync", category_menu),
        ("Product Sync", product_menu),
        ("Full Sync (Site 1 → Site 2)", full_sync_menu),
        ("Taxonomy Mirror (Site 1 → Site 2)", taxonomy_menu),
        ("Export Data", export_menu),
        ("Site Information", site_info),
        ("Exit", lambda: sys.exit(0)),
    ])


if __name__ == '__main__':
    try:
        main_menu()
    except KeyboardInterrupt:
        console.print("\n[yellow]Goodbye![/yellow]")
