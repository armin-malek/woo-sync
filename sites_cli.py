#!/usr/bin/env python3
"""CLI for managing WooCommerce sites stored in sites.db.

Examples:
    python sites_cli.py list
    python sites_cli.py add shop1 --domain https://shop1.example.com --key ck_... --secret cs_...
    python sites_cli.py test
    python sites_cli.py update shop1 --domain https://new-domain.example.com
    python sites_cli.py remove old-site
    python sites_cli.py import-env
"""
import click
from rich.console import Console
from rich.table import Table

from sites_db import DEFAULT_ENV_PATH, Site, SiteError, SiteNotFoundError, SitesDB
from woocommerce_client import WooCommerceClient

console = Console()


def _db() -> SitesDB:
    return SitesDB()


def _sites_table(sites) -> Table:
    table = Table(title="Configured sites")
    table.add_column("ID", style="cyan")
    table.add_column("Name", style="green")
    table.add_column("Domain")
    table.add_column("Key")
    table.add_column("Secret")
    for site in sites:
        table.add_row(str(site.id), site.name, site.domain, site.masked_key(), site.masked_secret())
    return table


@click.group()
def cli():
    """Manage WooCommerce sites for the sync suite."""


@cli.command("list")
@click.option("--test", is_flag=True, help="Test connectivity to every site.")
def list_sites(test):
    """List all sites in the database."""
    db = _db()
    sites = db.list()
    if not sites:
        console.print("[yellow]No sites configured yet.[/yellow]")
        console.print("Add one with: python sites_cli.py add <name> --domain <url> --key <ck_...> --secret <cs_...>")
        return
    console.print(_sites_table(sites))
    if test:
        for site in sites:
            status = _check(site)
            console.print(f"  {site.name}: {status}")


def _check(site: Site) -> str:
    try:
        client = WooCommerceClient(site)
        if client.test_connection():
            return "[green]connected[/green]"
        return "[red]failed[/red]"
    except Exception as exc:  # pragma: no cover - network/credentials
        return f"[red]error: {exc}[/red]"


@cli.command("add")
@click.argument("name")
@click.option("--domain", required=True, help="Site base URL, e.g. https://example.com")
@click.option("--key", "consumer_key", prompt="Consumer key", help="WooCommerce consumer key")
@click.option("--secret", "consumer_secret", prompt="Consumer secret", hide_input=True,
              help="WooCommerce consumer secret")
def add_site(name, domain, consumer_key, consumer_secret):
    """Add a site to the database."""
    try:
        site = _db().add(name, domain, consumer_key, consumer_secret)
    except SiteError as exc:
        console.print(f"[red]❌ {exc}[/red]")
        raise SystemExit(1)
    console.print(f"[green]✓ Added[/green] {site.name} ({site.domain}) with id {site.id}")


@cli.command("show")
@click.argument("name")
def show_site(name):
    """Show one site."""
    try:
        site = _db().require(name)
    except SiteNotFoundError as exc:
        console.print(f"[red]❌ {exc}[/red]")
        raise SystemExit(1)
    console.print(_sites_table([site]))
    console.print(f"  Connectivity: {_check(site)}")


@cli.command("update")
@click.argument("name")
@click.option("--name", "new_name", default=None, help="New site name")
@click.option("--domain", default=None, help="New domain")
@click.option("--key", "consumer_key", default=None, help="New consumer key")
@click.option("--secret", "consumer_secret", default=None, help="New consumer secret")
def update_site(name, new_name, domain, consumer_key, consumer_secret):
    """Update an existing site."""
    try:
        site = _db().update(name, new_name, domain, consumer_key, consumer_secret)
    except SiteError as exc:
        console.print(f"[red]❌ {exc}[/red]")
        raise SystemExit(1)
    console.print(f"[green]✓ Updated[/green] {site.name} ({site.domain})")


@cli.command("remove")
@click.argument("name")
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation.")
def remove_site(name, yes):
    """Remove a site from the database."""
    db = _db()
    try:
        site = db.require(name)
    except SiteNotFoundError as exc:
        console.print(f"[red]❌ {exc}[/red]")
        raise SystemExit(1)
    if not yes and not click.confirm(f"Remove {site.label}?", default=False):
        console.print("[yellow]Cancelled.[/yellow]")
        return
    db.remove(site.id)
    console.print(f"[green]✓ Removed[/green] {site.name}")


@cli.command("test")
@click.argument("name", required=False)
def test_sites(name):
    """Test API connectivity for one or all sites."""
    db = _db()
    sites = [db.require(name)] if name else db.list()
    if not sites:
        console.print("[yellow]No sites configured yet.[/yellow]")
        return
    for site in sites:
        console.print(f"  {site.name} ({site.domain}): {_check(site)}")


@cli.command("import-env")
@click.option("--file", "env_file", type=click.Path(exists=True, dir_okay=False), default=None,
              help="Path to a .env file (default: project .env)")
def import_env(env_file):
    """Import sites from a legacy .env file (skips domains already present)."""
    path = env_file or DEFAULT_ENV_PATH
    if not path.exists():
        console.print(f"[red]❌ .env not found at {path}[/red]")
        raise SystemExit(1)
    added = _db().import_from_env(path)
    if not added:
        console.print("[yellow]No new sites were imported.[/yellow]")
        return
    for site in added:
        console.print(f"[green]✓ Imported[/green] {site.name} ({site.domain})")


if __name__ == "__main__":
    cli()
