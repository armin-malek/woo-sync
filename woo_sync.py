#!/usr/bin/env python3
"""
WooCommerce Category Sync CLI Tool
Sync product categories between two WooCommerce sites.
"""
import sys
import click
from rich.console import Console
from rich.table import Table

from woocommerce_client import WooCommerceClient
from category_sync import CategorySync

console = Console()

@click.group()
def cli():
    """WooCommerce Category Sync - Move product categories between WooCommerce sites."""
    pass

@cli.command()
@click.option('--site', type=click.Choice(['1', '2']), required=True, help='Site number to test (1 or 2)')
def test_connection(site):
    """Test connection to a WooCommerce site."""
    site_num = int(site)
    console.print(f"[cyan]Testing connection to Site {site_num}...[/cyan]")
    
    try:
        client = WooCommerceClient(site_num)
        if client.test_connection():
            console.print(f"[green]✓ Successfully connected to Site {site_num}[/green]")
            console.print(f"  Domain: {client.domain}")
        else:
            console.print(f"[red]❌ Failed to connect to Site {site_num}[/red]")
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")

@cli.command()
@click.option('--site', type=click.Choice(['1', '2']), required=True, help='Site number (1 or 2)')
def list_categories(site):
    """List all product categories from a WooCommerce site."""
    site_num = int(site)
    console.print(f"[cyan]Fetching categories from Site {site_num}...[/cyan]")
    
    try:
        client = WooCommerceClient(site_num)
        categories = client.get_all_categories()
        
        if not categories:
            console.print(f"[yellow]No categories found on Site {site_num}[/yellow]")
            return
        
        # Display categories in a table
        table = Table(title=f"Categories from Site {site_num}")
        table.add_column("ID", style="cyan")
        table.add_column("Name", style="green")
        table.add_column("Slug", style="yellow")
        table.add_column("Count", style="magenta")
        
        for cat in categories:
            table.add_row(
                str(cat['id']),
                cat['name'],
                cat['slug'],
                str(cat.get('count', 0))
            )
        
        console.print(table)
        console.print(f"[green]✓ Found {len(categories)} categories[/green]")
        
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")

@cli.command()
@click.option('--dry-run', is_flag=True, help='Show what would be done without making changes')
@click.option('--update-existing', is_flag=True, help='Update existing categories with source data')
def sync(dry_run, update_existing):
    """Sync categories from Site 1 to Site 2."""
    if dry_run:
        console.print("[yellow]⚠  DRY RUN MODE - No changes will be made[/yellow]")
    
    try:
        sync_tool = CategorySync()
        sync_tool.sync_categories(dry_run=dry_run, update_existing=update_existing)
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")
        sys.exit(1)

@cli.command()
@click.option('--filename', default='categories_export.json', help='Output filename')
def export(filename):
    """Export categories from Site 1 to a JSON file."""
    try:
        sync_tool = CategorySync()
        sync_tool.export_categories(filename)
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")
        sys.exit(1)

@cli.command()
def compare():
    """Compare categories between Site 1 and Site 2."""
    try:
        sync_tool = CategorySync()
        
        # Get categories from both sites
        console.print("[cyan]Fetching categories...[/cyan]")
        source_categories = sync_tool.source_client.get_all_categories()
        dest_categories = sync_tool.destination_client.get_all_categories()
        
        # Compare
        comparison = sync_tool.compare_categories(source_categories, dest_categories)
        sync_tool.display_comparison(comparison)
        
    except Exception as e:
        console.print(f"[red]❌ Error: {str(e)}[/red]")
        sys.exit(1)

@cli.command()
def info():
    """Show information about configured sites."""
    console.print("[bold blue]WooCommerce Site Configuration[/bold blue]")
    
    try:
        # Try to create clients to validate configuration
        client1 = WooCommerceClient(1)
        client2 = WooCommerceClient(2)
        
        table = Table(title="Site Information")
        table.add_column("Site", style="cyan")
        table.add_column("Domain", style="green")
        table.add_column("Status", style="yellow")
        
        # Test connections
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

if __name__ == '__main__':
    cli()