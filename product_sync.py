"""
Product synchronization logic for moving products between WooCommerce sites.
"""
import json
from typing import Dict, List, Optional
from rich.console import Console
from rich.table import Table
from rich.progress import Progress

from woocommerce_client import WooCommerceClient
from category_sync import CategorySync

console = Console()

class ProductSync:
    """Handle synchronization of products between two WooCommerce sites."""

    def __init__(self):
        """Initialize the product sync with both site clients."""
        self.source_client = WooCommerceClient(1)
        self.destination_client = WooCommerceClient(2)

    # ------------------------------------------------------------------
    # Lookup maps
    # ------------------------------------------------------------------

    def build_category_map(self) -> Dict[int, int]:
        """
        Map source category IDs to destination category IDs by slug/name.
        
        Returns:
            Dictionary mapping source category ID -> destination category ID
        """
        source_cats = self.source_client.get_all_categories()
        dest_cats = self.destination_client.get_all_categories()
        dest_by_slug = {c.get('slug'): c for c in dest_cats}
        dest_by_name = {c.get('name', '').lower(): c for c in dest_cats}

        mapping = {}
        for sc in source_cats:
            match = dest_by_slug.get(sc.get('slug')) or dest_by_name.get(sc.get('name', '').lower())
            if match:
                mapping[sc['id']] = match['id']
        return mapping

    def build_brand_map(self) -> Dict[int, int]:
        """
        Map source brand IDs to destination brand IDs by slug/name.
        
        Returns:
            Dictionary mapping source brand ID -> destination brand ID
        """
        source_brands = self.source_client.get_all_brands()
        dest_brands = self.destination_client.get_all_brands()

        if not source_brands or not dest_brands:
            return {}

        dest_by_slug = {b.get('slug'): b for b in dest_brands}
        dest_by_name = {b.get('name', '').lower(): b for b in dest_brands}

        mapping = {}
        for sb in source_brands:
            match = dest_by_slug.get(sb.get('slug')) or dest_by_name.get(sb.get('name', '').lower())
            if match:
                mapping[sb['id']] = match['id']
        return mapping

    # ------------------------------------------------------------------
    # Data building
    # ------------------------------------------------------------------

    @staticmethod
    def _build_attributes(product: Dict) -> List[Dict]:
        """Build attribute payload from a product (terms matched by name)."""
        attributes = []
        for attr in product.get('attributes', []):
            attr_data = {'name': attr.get('name', '')}
            options = attr.get('options', [])
            if options:
                attr_data['options'] = options
            elif not attr.get('visible'):
                continue
            if attr.get('variation'):
                attr_data['variation'] = True
            if attr_data.get('name'):
                attributes.append(attr_data)
        return attributes

    def build_meta_data(self, source_product: Dict, dest_product: Optional[Dict] = None) -> List[Dict]:
        """
        Build meta_data payload for create/update.

        Internal keys (starting with '_') are skipped. On update, existing
        destination meta IDs are mapped by key so values are updated rather
        than duplicated.
        """
        source_metas = {
            m['key']: m['value']
            for m in source_product.get('meta_data', [])
            if not str(m.get('key', '')).startswith('_')
        }

        if dest_product is None:
            return [{'key': k, 'value': v} for k, v in source_metas.items()]

        dest_meta_ids = {m['key']: m.get('id') for m in dest_product.get('meta_data', [])}

        meta_data = []
        for key, value in source_metas.items():
            entry = {'key': key, 'value': value}
            if dest_meta_ids.get(key):
                entry['id'] = dest_meta_ids[key]
            meta_data.append(entry)
        return meta_data

    def build_product_data(self, product: Dict, category_map: Dict[int, int],
                           brand_map: Dict[int, int], sync_price: bool = True,
                           sync_stock: bool = True) -> Dict:
        """
        Build a full payload for creating a product on the destination site.

        Args:
            product: Source product data
            category_map: Source category ID -> destination category ID
            brand_map: Source brand ID -> destination brand ID
            sync_price: If False, price fields are left untouched
            sync_stock: If False, stock fields are left untouched
        """
        data = {
            'name': product.get('name', ''),
            'type': product.get('type', 'simple'),
            'status': product.get('status', 'publish'),
            'description': product.get('description', ''),
            'short_description': product.get('short_description', ''),
            'sku': product.get('sku', ''),
            'tax_class': product.get('tax_class', ''),
            'weight': product.get('weight', ''),
        }

        dimensions = product.get('dimensions') or {}
        if any(dimensions.get(k) for k in ('length', 'width', 'height')):
            data['dimensions'] = dimensions

        # Price
        if sync_price:
            if product.get('regular_price'):
                data['regular_price'] = product['regular_price']
            if product.get('sale_price'):
                data['sale_price'] = product['sale_price']

        # Stock
        if sync_stock:
            data['manage_stock'] = product.get('manage_stock', False)
            if product.get('manage_stock') and product.get('stock_quantity') is not None:
                data['stock_quantity'] = product.get('stock_quantity')
            data['stock_status'] = product.get('stock_status', 'instock')

        # Categories (mapped)
        mapped_categories = [
            {'id': category_map[c['id']]}
            for c in product.get('categories', [])
            if c['id'] in category_map
        ]
        if mapped_categories:
            data['categories'] = mapped_categories

        # Brands (mapped)
        mapped_brands = [
            {'id': brand_map[b['id']]}
            for b in product.get('brands', [])
            if b['id'] in brand_map
        ]
        if mapped_brands:
            data['brands'] = mapped_brands

        # Tags (matched/created by name)
        if product.get('tags'):
            data['tags'] = [{'name': t['name']} for t in product['tags'] if t.get('name')]

        # Featured image + gallery
        if product.get('images'):
            srcs = [img['src'] for img in product['images'] if img.get('src')]
            if srcs:
                data['images'] = [{'src': src} for src in srcs]

        # Attributes
        attributes = self._build_attributes(product)
        if attributes:
            data['attributes'] = attributes

        # Meta data
        meta_data = self.build_meta_data(product)
        if meta_data:
            data['meta_data'] = meta_data

        return data

    def build_update_data(self, diff: Dict, source_product: Dict, dest_product: Dict,
                          category_map: Dict[int, int], brand_map: Dict[int, int],
                          sync_price: bool, sync_stock: bool) -> Dict:
        """
        Build an update payload containing only the differing fields.

        Price/stock are only included when the corresponding sync flag is enabled,
        otherwise those fields are left untouched on the destination.
        """
        data = {}

        if diff['basic']:
            basic_fields = [
                'name', 'type', 'status', 'description', 'short_description',
                'sku', 'tax_class', 'weight'
            ]
            for field in basic_fields:
                if source_product.get(field) is not None:
                    data[field] = source_product[field]

            dimensions = source_product.get('dimensions') or {}
            if any(dimensions.get(k) for k in ('length', 'width', 'height')):
                data['dimensions'] = dimensions

            if source_product.get('tags'):
                data['tags'] = [{'name': t['name']} for t in source_product['tags'] if t.get('name')]

            attributes = self._build_attributes(source_product)
            if attributes:
                data['attributes'] = attributes

        if diff['price'] and sync_price:
            if source_product.get('regular_price'):
                data['regular_price'] = source_product['regular_price']
            if source_product.get('sale_price'):
                data['sale_price'] = source_product['sale_price']

        if diff['stock'] and sync_stock:
            data['manage_stock'] = source_product.get('manage_stock', False)
            if source_product.get('manage_stock') and source_product.get('stock_quantity') is not None:
                data['stock_quantity'] = source_product.get('stock_quantity')
            data['stock_status'] = source_product.get('stock_status', 'instock')

        if diff['image']:
            if source_product.get('images'):
                srcs = [img['src'] for img in source_product['images'] if img.get('src')]
                if srcs:
                    data['images'] = [{'src': src} for src in srcs]

        if diff['categories']:
            mapped = [
                {'id': category_map[c['id']]}
                for c in source_product.get('categories', [])
                if c['id'] in category_map
            ]
            data['categories'] = mapped

        if diff['brands']:
            mapped = [
                {'id': brand_map[b['id']]}
                for b in source_product.get('brands', [])
                if b['id'] in brand_map
            ]
            data['brands'] = mapped

        if diff['meta']:
            meta_data = self.build_meta_data(source_product, dest_product)
            if meta_data:
                data['meta_data'] = meta_data

        return data

    # ------------------------------------------------------------------
    # Comparison / diff
    # ------------------------------------------------------------------

    def compare_products(self, source_products: List[Dict], dest_products: List[Dict]) -> Dict:
        """
        Compare products between source and destination.
        
        Products are matched by SKU first, then by name.
        """
        dest_by_sku = {}
        dest_by_name = {}
        for product in dest_products:
            sku = product.get('sku', '')
            if sku:
                dest_by_sku[sku.lower()] = product
            name = product.get('name', '').lower()
            if name:
                dest_by_name.setdefault(name, product)

        to_create = []
        existing = []
        for source_product in source_products:
            sku = source_product.get('sku', '')
            match = None
            if sku and sku.lower() in dest_by_sku:
                match = dest_by_sku[sku.lower()]
            elif source_product.get('name', '').lower() in dest_by_name:
                match = dest_by_name[source_product['name'].lower()]

            if match:
                existing.append({'source': source_product, 'destination': match})
            else:
                to_create.append(source_product)

        return {
            'total_source': len(source_products),
            'total_destination': len(dest_products),
            'to_create': to_create,
            'existing': existing
        }

    def diff_products(self, source_product: Dict, dest_product: Dict,
                      category_map: Dict[int, int], brand_map: Dict[int, int]) -> Dict:
        """
        Compute which field groups differ between a source and destination product.
        """
        diff = {
            'basic': False,
            'price': False,
            'stock': False,
            'image': False,
            'categories': False,
            'brands': False,
            'meta': False,
        }

        # Basic fields
        basic_fields = ['name', 'description', 'short_description', 'sku', 'status',
                        'type', 'weight', 'tax_class']
        for field in basic_fields:
            if (source_product.get(field) or '') != (dest_product.get(field) or ''):
                diff['basic'] = True
                break

        if not diff['basic']:
            sd = source_product.get('dimensions') or {}
            dd = dest_product.get('dimensions') or {}
            if any(str(sd.get(k) or '') != str(dd.get(k) or '') for k in ('length', 'width', 'height')):
                diff['basic'] = True

        if not diff['basic']:
            sa = {(a.get('name'), tuple(a.get('options', []))) for a in source_product.get('attributes', [])}
            da = {(a.get('name'), tuple(a.get('options', []))) for a in dest_product.get('attributes', [])}
            if sa != da:
                diff['basic'] = True

        if not diff['basic']:
            st = sorted(t.get('name') for t in source_product.get('tags', []))
            dt = sorted(t.get('name') for t in dest_product.get('tags', []))
            if st != dt:
                diff['basic'] = True

        # Price
        if ((source_product.get('regular_price') or '') != (dest_product.get('regular_price') or '') or
                (source_product.get('sale_price') or '') != (dest_product.get('sale_price') or '')):
            diff['price'] = True

        # Stock
        if (str(source_product.get('stock_quantity') or '') != str(dest_product.get('stock_quantity') or '') or
                (source_product.get('stock_status') or '') != (dest_product.get('stock_status') or '') or
                bool(source_product.get('manage_stock')) != bool(dest_product.get('manage_stock'))):
            diff['stock'] = True

        # Images (featured + gallery)
        source_imgs = [i.get('src') for i in source_product.get('images', [])]
        dest_imgs = [i.get('src') for i in dest_product.get('images', [])]
        if source_imgs != dest_imgs:
            diff['image'] = True

        # Categories
        source_cat_ids = sorted(
            category_map[c['id']] for c in source_product.get('categories', []) if c['id'] in category_map
        )
        dest_cat_ids = sorted(c.get('id') for c in dest_product.get('categories', []))
        if source_cat_ids != dest_cat_ids:
            diff['categories'] = True

        # Brands
        source_brand_ids = sorted(
            brand_map[b['id']] for b in source_product.get('brands', []) if b['id'] in brand_map
        )
        dest_brand_ids = sorted(b.get('id') for b in dest_product.get('brands', []))
        if source_brand_ids != dest_brand_ids:
            diff['brands'] = True

        # Meta data (non-internal keys only)
        source_metas = {
            m['key']: m['value'] for m in source_product.get('meta_data', [])
            if not str(m.get('key', '')).startswith('_')
        }
        dest_metas = {
            m['key']: m['value'] for m in dest_product.get('meta_data', [])
            if not str(m.get('key', '')).startswith('_')
        }
        if source_metas != dest_metas:
            diff['meta'] = True

        return diff

    # ------------------------------------------------------------------
    # Sync
    # ------------------------------------------------------------------

    @staticmethod
    def prompt_yes_no(message: str) -> bool:
        """Ask the user a yes/no question, defaulting to No."""
        try:
            answer = console.input(f"  {message} [bold](y/N):[/bold] ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return False
        return answer in ('y', 'yes')

    def sync_products(self, dry_run: bool = False, update_existing: bool = False,
                      sync_categories_first: bool = True,
                      sync_price: Optional[bool] = None,
                      sync_stock: Optional[bool] = None) -> Dict:
        """
        Synchronize products from source to destination.
        
        Args:
            dry_run: If True, only show what would be done without making changes
            update_existing: If True, update existing products with source data
            sync_categories_first: If True, ensure categories exist before syncing products
            sync_price: If None, ask the user whether to sync prices; False leaves prices untouched
            sync_stock: If None, ask the user whether to sync stock; False leaves stock untouched
            
        Returns:
            Dictionary with sync results
        """
        console.print("[bold blue]Starting product synchronization...[/bold blue]")

        # Test connections
        console.print("[cyan]Testing connections...[/cyan]")
        if not self.source_client.test_connection():
            console.print("[red]❌ Failed to connect to source site[/red]")
            return {"error": "Failed to connect to source site"}

        if not self.destination_client.test_connection():
            console.print("[red]❌ Failed to connect to destination site[/red]")
            return {"error": "Failed to connect to destination site"}

        console.print("[green]✓ Connections successful[/green]")

        # Ask whether to sync prices and stock (skipped in dry run, defaults to True for preview)
        if dry_run:
            sync_price = True if sync_price is None else sync_price
            sync_stock = True if sync_stock is None else sync_stock
        else:
            if sync_price is None:
                sync_price = self.prompt_yes_no("Sync product prices from source to destination?")
            if sync_stock is None:
                sync_stock = self.prompt_yes_no("Sync product stock from source to destination?")

        console.print(
            f"  [cyan]Prices:[/cyan] {'[green]will be synced[/green]' if sync_price else '[yellow]left untouched[/yellow]'} | "
            f"[cyan]Stock:[/cyan] {'[green]will be synced[/green]' if sync_stock else '[yellow]left untouched[/yellow]'}"
        )

        # Optionally sync categories first so category mapping is complete
        if sync_categories_first:
            console.print("\n[cyan]Ensuring categories exist on destination...[/cyan]")
            CategorySync().sync_categories(dry_run=dry_run, update_existing=False)

        console.print("\n[cyan]Building category mapping...[/cyan]")
        category_map = self.build_category_map()
        console.print(f"[green]✓ Mapped {len(category_map)} categories[/green]")

        console.print("[cyan]Building brand mapping...[/cyan]")
        brand_map = self.build_brand_map()
        if brand_map:
            console.print(f"[green]✓ Mapped {len(brand_map)} brands[/green]")
        else:
            console.print("[dim]No brands found/feature not enabled - skipping brands[/dim]")

        # Get products from both sites
        with Progress() as progress:
            task1 = progress.add_task("[cyan]Fetching products from source site...", total=None)
            source_products = self.source_client.get_all_products()
            progress.update(task1, completed=True)

            task2 = progress.add_task("[cyan]Fetching products from destination site...", total=None)
            dest_products = self.destination_client.get_all_products()
            progress.update(task2, completed=True)

        # Compare products
        comparison = self.compare_products(source_products, dest_products)
        self.display_comparison(comparison)

        results = {
            'compared': comparison,
            'created': [],
            'updated': [],
            'skipped': [],
            'errors': []
        }

        # Create new products
        if comparison['to_create']:
            console.print(f"\n[bold yellow]Creating {len(comparison['to_create'])} new products:[/bold yellow]")

            for product in comparison['to_create']:
                product_data = self.build_product_data(product, category_map, brand_map, sync_price, sync_stock)

                if not dry_run:
                    try:
                        console.print(f"  Creating: {product.get('name', '(unnamed)')}", end="")
                        if product_data.get('sku'):
                            console.print(f" [dim](SKU: {product_data['sku']})[/dim]", end="")
                        console.print("...", end="")

                        created = self.destination_client.create_product(product_data)
                        results['created'].append(created)
                        console.print("[green] ✓[/green]")
                    except Exception as e:
                        console.print(f"[red] ✗ Error: {str(e)}[/red]")
                        results['errors'].append({
                            'product': product.get('name', '(unnamed)'),
                            'error': str(e)
                        })
                else:
                    sku_info = f" (SKU: {product_data.get('sku')})" if product_data.get('sku') else ""
                    console.print(f"  [dim]Would create: {product.get('name', '(unnamed)')}{sku_info}[/dim]")

        # Update existing products if requested
        if update_existing and comparison['existing']:
            console.print(f"\n[bold yellow]Updating {len(comparison['existing'])} existing products:[/bold yellow]")

            for pair in comparison['existing']:
                source_product = pair['source']
                dest_product = pair['destination']

                diff = self.diff_products(source_product, dest_product, category_map, brand_map)
                if not any(diff.values()):
                    continue

                product_name = source_product.get('name', '(unnamed)')

                if not dry_run:
                    console.print(f"  Differences found for '{product_name}':")
                    labels = {
                        'basic': 'Details (title, description, attrs, etc.)',
                        'price': 'Price',
                        'stock': 'Stock',
                        'image': 'Images (featured/gallery)',
                        'categories': 'Categories',
                        'brands': 'Brands',
                        'meta': 'Meta data'
                    }
                    for key, changed in diff.items():
                        if changed:
                            console.print(f"    [dim]- {labels[key]} differs[/dim]")

                if diff['price'] and not sync_price:
                    console.print(f"    [dim]~ Price differs ({source_product.get('regular_price')} vs {dest_product.get('regular_price')}) - left untouched[/dim]")

                if diff['stock'] and not sync_stock:
                    console.print(f"    [dim]~ Stock differs ({source_product.get('stock_quantity')} vs {dest_product.get('stock_quantity')}) - left untouched[/dim]")

                update_data = self.build_update_data(
                    diff, source_product, dest_product, category_map, brand_map,
                    sync_price, sync_stock
                )

                if not update_data:
                    console.print(f"  [dim]Skipping '{product_name}' - no changes accepted[/dim]")
                    results['skipped'].append(product_name)
                    continue

                if not dry_run:
                    try:
                        console.print(f"  Updating: {product_name}...", end="")
                        updated = self.destination_client.update_product(dest_product['id'], update_data)
                        results['updated'].append(updated)
                        console.print("[green] ✓[/green]")
                    except Exception as e:
                        console.print(f"[red] ✗ Error: {str(e)}[/red]")
                        results['errors'].append({
                            'product': product_name,
                            'error': str(e)
                        })
                else:
                    console.print(f"  [dim]Would update: {product_name}[/dim]")

        # Display summary
        self.display_summary(results, dry_run)

        return results

    # ------------------------------------------------------------------
    # Display
    # ------------------------------------------------------------------

    def display_comparison(self, comparison: Dict):
        """Display comparison results in a table."""
        table = Table(title="Product Comparison")
        table.add_column("Metric", style="cyan")
        table.add_column("Count", style="green")

        table.add_row("Total in Source", str(comparison['total_source']))
        table.add_row("Total in Destination", str(comparison['total_destination']))
        table.add_row("To Create", str(len(comparison['to_create'])))
        table.add_row("Already Exist", str(len(comparison['existing'])))

        console.print(table)

        if comparison['to_create']:
            console.print("\n[bold]Products to create:[/bold]")
            for i, product in enumerate(comparison['to_create'][:50], 1):
                sku_info = f" [dim](SKU: {product.get('sku', '')})[/dim]" if product.get('sku') else ""
                console.print(f"  {i}. {product.get('name', '(unnamed)')}{sku_info}")
            if len(comparison['to_create']) > 50:
                console.print(f"  [dim]... and {len(comparison['to_create']) - 50} more[/dim]")

    def display_summary(self, results: Dict, dry_run: bool):
        """Display synchronization summary."""
        console.print("\n[bold blue]Synchronization Summary[/bold blue]")

        if dry_run:
            console.print("[yellow]⚠  DRY RUN - No changes were made[/yellow]")

        table = Table(title="Results")
        table.add_column("Action", style="cyan")
        table.add_column("Count", style="green")

        table.add_row("Products Created", str(len(results.get('created', []))))
        table.add_row("Products Updated", str(len(results.get('updated', []))))
        table.add_row("Skipped (no changes accepted)", str(len(results.get('skipped', []))))
        table.add_row("Errors", str(len(results.get('errors', []))))

        console.print(table)

        if results.get('errors'):
            console.print("\n[bold red]Errors:[/bold red]")
            for error in results['errors']:
                console.print(f"  • {error['product']}: {error['error']}")

    # ------------------------------------------------------------------
    # Export
    # ------------------------------------------------------------------

    def export_products(self, filename: str = "products_export.json"):
        """
        Export products from source site to a JSON file.
        
        Args:
            filename: Name of the output file
            
        Returns:
            List of exported product data
        """
        console.print(f"[cyan]Exporting products to {filename}...[/cyan]")

        products = self.source_client.get_all_products()

        export_data = []
        for product in products:
            export_data.append({
                'name': product.get('name', ''),
                'type': product.get('type', 'simple'),
                'status': product.get('status', 'publish'),
                'regular_price': product.get('regular_price', ''),
                'sale_price': product.get('sale_price', ''),
                'sku': product.get('sku', ''),
                'description': product.get('description', ''),
                'short_description': product.get('short_description', ''),
                'categories': [cat.get('name', '') for cat in product.get('categories', [])],
                'brands': [b.get('name', '') for b in product.get('brands', [])],
                'tags': [tag.get('name', '') for tag in product.get('tags', [])],
                'images': [img.get('src', '') for img in product.get('images', [])],
                'stock_quantity': product.get('stock_quantity'),
                'stock_status': product.get('stock_status', 'instock'),
                'manage_stock': product.get('manage_stock', False),
                'weight': product.get('weight', ''),
                'dimensions': product.get('dimensions', {}),
                'attributes': product.get('attributes', []),
                'meta_data': [
                    {k: m[k] for k in ('key', 'value') if k in m}
                    for m in product.get('meta_data', [])
                    if not str(m.get('key', '')).startswith('_')
                ]
            })

        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)

        console.print(f"[green]✓ Exported {len(export_data)} products to {filename}[/green]")

        return export_data
