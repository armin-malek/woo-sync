"""
Category synchronization logic for moving categories between WooCommerce sites.
"""
import json
from typing import Dict, List, Optional
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, BarColumn, TextColumn

from woocommerce_client import WooCommerceClient, client_for

console = Console()

class CategorySync:
    """Handle synchronization of categories between two WooCommerce sites."""
    
    def __init__(self, source=None, destination=None):
        """Initialize the category sync with the source and destination sites.

        Defaults to sites with IDs 1 and 2 (the original two-site setup). The
        destination client is resolved lazily so export-only use can omit it.
        """
        self.source_client = client_for(source if source is not None else 1)
        self._destination = destination
        self._destination_client = None

    @property
    def destination_client(self) -> WooCommerceClient:
        if self._destination_client is None:
            self._destination_client = client_for(
                self._destination if self._destination is not None else 2
            )
        return self._destination_client
        
    def compare_categories(self, source_categories: List[Dict], dest_categories: List[Dict]) -> Dict:
        """
        Compare categories between source and destination.
        
        Args:
            source_categories: List of categories from source site
            dest_categories: List of categories from destination site
            
        Returns:
            Dictionary with comparison results
        """
        # Create dictionaries for easy lookup
        source_by_id = {cat['id']: cat for cat in source_categories}
        source_by_name = {cat['name'].lower(): cat for cat in source_categories}
        source_by_slug = {cat['slug']: cat for cat in source_categories}
        dest_by_name = {cat['name'].lower(): cat for cat in dest_categories}
        dest_by_slug = {cat['slug']: cat for cat in dest_categories}
        
        # Find categories that need to be created
        to_create = []
        for source_cat in source_categories:
            source_name = source_cat['name'].lower()
            source_slug = source_cat['slug']
            
            # Check if category exists by name or slug
            if source_name not in dest_by_name and source_slug not in dest_by_slug:
                to_create.append(source_cat)
        
        # Find categories that exist in both (potential updates)
        existing = []
        for source_cat in source_categories:
            source_name = source_cat['name'].lower()
            if source_name in dest_by_name:
                existing.append({
                    'source': source_cat,
                    'destination': dest_by_name[source_name]
                })
        
        # Build parent-child relationship mapping for source categories
        parent_child_map = {}
        for source_cat in source_categories:
            parent_id = source_cat.get('parent', 0)
            if parent_id not in parent_child_map:
                parent_child_map[parent_id] = []
            parent_child_map[parent_id].append(source_cat)
        
        # Create dependency tree for creation order
        creation_order = []
        visited = set()
        
        def add_category_with_dependencies(category):
            if category['id'] in visited:
                return
            
            parent_id = category.get('parent', 0)
            if parent_id != 0 and parent_id in source_by_id:
                # First add parent if it exists in source
                parent_cat = source_by_id[parent_id]
                add_category_with_dependencies(parent_cat)
            
            creation_order.append(category)
            visited.add(category['id'])
        
        # Start with categories to create, in dependency order
        for source_cat in to_create:
            add_category_with_dependencies(source_cat)
        
        # Filter to_create to maintain the correct order
        ordered_to_create = [cat for cat in creation_order if cat in to_create]
        
        return {
            'total_source': len(source_categories),
            'total_destination': len(dest_categories),
            'to_create': ordered_to_create,  # Now ordered by dependencies
            'existing': existing,
            'source_by_id': source_by_id,
            'dest_by_name': dest_by_name,
            'dest_by_slug': dest_by_slug
        }
    
    def sync_categories(self, dry_run: bool = False, update_existing: bool = False) -> Dict:
        """
        Synchronize categories from source to destination.
        
        Args:
            dry_run: If True, only show what would be done without making changes
            update_existing: If True, update existing categories with source data
            
        Returns:
            Dictionary with sync results
        """
        console.print("[bold blue]Starting category synchronization...[/bold blue]")
        
        # Test connections
        console.print("[cyan]Testing connections...[/cyan]")
        if not self.source_client.test_connection():
            console.print("[red]❌ Failed to connect to source site[/red]")
            return {"error": "Failed to connect to source site"}
        
        if not self.destination_client.test_connection():
            console.print("[red]❌ Failed to connect to destination site[/red]")
            return {"error": "Failed to connect to destination site"}
        
        console.print("[green]✓ Connections successful[/green]")
        
        # Get categories from both sites
        with Progress() as progress:
            task1 = progress.add_task("[cyan]Fetching categories from source site...", total=None)
            source_categories = self.source_client.get_all_categories()
            progress.update(task1, completed=True)
            
            task2 = progress.add_task("[cyan]Fetching categories from destination site...", total=None)
            dest_categories = self.destination_client.get_all_categories()
            progress.update(task2, completed=True)
        
        # Compare categories
        comparison = self.compare_categories(source_categories, dest_categories)
        
        # Display comparison results
        self.display_comparison(comparison)
        
        results = {
            'compared': comparison,
            'created': [],
            'updated': [],
            'errors': []
        }
        
        # Create new categories in correct order (parents first)
        if comparison['to_create']:
            console.print(f"\n[bold yellow]Creating {len(comparison['to_create'])} new categories in order (parents first):[/bold yellow]")

            # Track created categories to map parent IDs
            created_category_map = {}  # source_id -> dest_id
            dest_by_name = comparison.get('dest_by_name', {})
            dest_by_slug = comparison.get('dest_by_slug', {})

            with Progress(
                TextColumn("[bold cyan]{task.description}"),
                BarColumn(),
                TextColumn("{task.completed}/{task.total} done"),
                console=console,
            ) as progress:
                task = progress.add_task("Creating", total=len(comparison['to_create']))

                for category in comparison['to_create']:
                    progress.update(task, description=f"Creating {category['name']}")

                    # Prepare category data for creation
                    category_data = {
                        'name': category['name'],
                        'slug': category['slug'],
                        'description': category.get('description', ''),
                        'display': category.get('display', 'default'),
                        'image': category.get('image', {})
                    }

                    # Handle parent relationship
                    parent_id = category.get('parent', 0)
                    if parent_id != 0:
                        # Check if parent was already created in this sync
                        if parent_id in created_category_map:
                            category_data['parent'] = created_category_map[parent_id]
                        else:
                            # Check if parent exists in destination by name
                            source_by_id = comparison.get('source_by_id', {})
                            if parent_id in source_by_id:
                                parent_cat = source_by_id[parent_id]
                                parent_name = parent_cat['name'].lower()
                                if parent_name in dest_by_name:
                                    category_data['parent'] = dest_by_name[parent_name]['id']
                                else:
                                    progress.console.print(f"[yellow]  Warning: Parent category '{parent_cat['name']}' not found in destination, creating as top-level[/yellow]")
                                    # Parent will be created later or doesn't exist, create as top-level
                                    category_data['parent'] = 0

                    parent_info = ""
                    if 'parent' in category_data and category_data['parent'] != 0:
                        parent_info = f" (parent ID: {category_data['parent']})"

                    if not dry_run:
                        try:
                            created = self.destination_client.create_category(category_data)
                            results['created'].append(created)

                            # Map source ID to destination ID for child categories
                            created_category_map[category['id']] = created['id']

                            progress.console.print(f"  Creating: {category['name']}{parent_info}... [green]✓[/green]")
                        except Exception as e:
                            progress.console.print(f"  Creating: {category['name']}{parent_info}... [red]✗ Error: {str(e)}[/red]")
                            results['errors'].append({
                                'category': category['name'],
                                'error': str(e)
                            })
                    else:
                        progress.console.print(f"  [dim]Would create: {category['name']}{parent_info}[/dim]")

                    progress.advance(task)

        # Update existing categories if requested
        if update_existing and comparison['existing']:
            console.print(f"\n[bold yellow]Updating {len(comparison['existing'])} existing categories:[/bold yellow]")

            with Progress(
                TextColumn("[bold cyan]{task.description}"),
                BarColumn(),
                TextColumn("{task.completed}/{task.total} done"),
                console=console,
            ) as progress:
                task = progress.add_task("Updating", total=len(comparison['existing']))

                for pair in comparison['existing']:
                    source_cat = pair['source']
                    dest_cat = pair['destination']
                    progress.update(task, description=f"Updating {source_cat['name']}")

                    # Check if update is needed
                    source_image = source_cat.get('image') or {}
                    dest_image = dest_cat.get('image') or {}
                    needs_image_update = (source_image.get('id') or source_image.get('src')) != (dest_image.get('id') or dest_image.get('src'))
                    needs_update = (
                        source_cat.get('description', '') != dest_cat.get('description', '') or
                        source_cat.get('display', 'default') != dest_cat.get('display', 'default') or
                        needs_image_update
                    )

                    if needs_update:
                        update_data = {
                            'description': source_cat.get('description', ''),
                            'display': source_cat.get('display', 'default')
                        }

                        # Sync image if it exists on the source category
                        if source_image:
                            update_data['image'] = source_image

                        if not dry_run:
                            try:
                                updated = self.destination_client.update_category(dest_cat['id'], update_data)
                                results['updated'].append(updated)
                                progress.console.print(f"  Updating: {source_cat['name']}... [green]✓[/green]")
                            except Exception as e:
                                progress.console.print(f"  Updating: {source_cat['name']}... [red]✗ Error: {str(e)}[/red]")
                                results['errors'].append({
                                    'category': source_cat['name'],
                                    'error': str(e)
                                })
                        else:
                            progress.console.print(f"  [dim]Would update: {source_cat['name']}[/dim]")

                    progress.advance(task)
        
        # Display summary
        self.display_summary(results, dry_run)
        
        return results
    
    def display_comparison(self, comparison: Dict):
        """Display comparison results in a table."""
        table = Table(title="Category Comparison")
        table.add_column("Metric", style="cyan")
        table.add_column("Count", style="green")
        
        table.add_row("Total in Source", str(comparison['total_source']))
        table.add_row("Total in Destination", str(comparison['total_destination']))
        table.add_row("To Create", str(len(comparison['to_create'])))
        table.add_row("Already Exist", str(len(comparison['existing'])))
        
        # Count parent vs child categories
        parent_categories = sum(1 for cat in comparison['to_create'] if cat.get('parent', 0) == 0)
        child_categories = len(comparison['to_create']) - parent_categories
        table.add_row("Parent Categories", str(parent_categories))
        table.add_row("Child Categories", str(child_categories))
        
        console.print(table)
        
        # Show categories to create if any
        if comparison['to_create']:
            console.print("\n[bold]Categories to create (in order):[/bold]")
            for i, cat in enumerate(comparison['to_create'], 1):
                parent_info = ""
                if cat.get('parent', 0) != 0:
                    parent_info = f" [dim](child of parent ID: {cat['parent']})[/dim]"
                console.print(f"  {i}. {cat['name']} (slug: {cat['slug']}){parent_info}")
    
    def display_summary(self, results: Dict, dry_run: bool):
        """Display synchronization summary."""
        console.print("\n[bold blue]Synchronization Summary[/bold blue]")
        
        if dry_run:
            console.print("[yellow]⚠  DRY RUN - No changes were made[/yellow]")
        
        table = Table(title="Results")
        table.add_column("Action", style="cyan")
        table.add_column("Count", style="green")
        
        table.add_row("Categories Created", str(len(results.get('created', []))))
        table.add_row("Categories Updated", str(len(results.get('updated', []))))
        table.add_row("Errors", str(len(results.get('errors', []))))
        
        console.print(table)
        
        if results.get('errors'):
            console.print("\n[bold red]Errors:[/bold red]")
            for error in results['errors']:
                console.print(f"  • {error['category']}: {error['error']}")
    
    def export_categories(self, filename: str = "categories_export.json"):
        """
        Export categories from source site to a JSON file.
        
        Args:
            filename: Name of the output file
        """
        console.print(f"[cyan]Exporting categories to {filename}...[/cyan]")
        
        categories = self.source_client.get_all_categories()
        
        # Remove sensitive data and format for export
        export_data = []
        for cat in categories:
            export_data.append({
                'name': cat['name'],
                'slug': cat['slug'],
                'description': cat.get('description', ''),
                'display': cat.get('display', 'default'),
                'parent': cat.get('parent', 0),
                'image': cat.get('image', {})
            })
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)
        
        console.print(f"[green]✓ Exported {len(export_data)} categories to {filename}[/green]")
        
        return export_data