"""
Product synchronization logic for moving products between WooCommerce sites.
"""
import json
import re
from uuid import uuid4
from typing import Dict, List, Optional, Tuple
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, BarColumn, TextColumn

from woocommerce_client import WooCommerceClient, client_for
from category_sync import CategorySync
from sync_paths import load_pair_map

console = Console()

class ProductSync:
    """Handle synchronization of products between two WooCommerce sites."""

    def __init__(self, source=None, destination=None):
        """Initialize the product sync with the source and destination sites.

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

    # ------------------------------------------------------------------
    # Lookup maps
    # ------------------------------------------------------------------

    def _load_saved_category_map(self) -> Dict[int, int]:
        """Load the persistent source->destination category map written by the mirror.

        Returns an empty dict when the map is missing or belongs to other sites.
        """
        data = load_pair_map(self.source_client.site, self.destination_client.site)
        if not data:
            return {}
        if (data.get("source") != self.source_client.domain
                or data.get("dest") != self.destination_client.domain):
            return {}
        return {int(k): int(v) for k, v in data.get("map", {}).items()}

    def build_category_map(self) -> Dict[int, int]:
        """
        Map source category IDs to destination category IDs.

        The persistent mirror map is used first (it survives renames and slug
        changes); categories missing from it fall back to slug/name matching.
        """
        source_cats = self.source_client.get_all_categories()
        dest_cats = self.destination_client.get_all_categories()
        dest_by_slug = {c.get('slug'): c for c in dest_cats}
        dest_by_name = {c.get('name', '').lower(): c for c in dest_cats}
        dest_ids = {c['id'] for c in dest_cats}
        saved = self._load_saved_category_map()

        mapping = {}
        used = set()
        for sc in source_cats:
            saved_id = saved.get(sc['id'])
            if saved_id in dest_ids and saved_id not in used:
                mapping[sc['id']] = saved_id
                used.add(saved_id)
                continue
            match = dest_by_slug.get(sc.get('slug')) or dest_by_name.get(sc.get('name', '').lower())
            if match and match['id'] not in used:
                mapping[sc['id']] = match['id']
                used.add(match['id'])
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

    @staticmethod
    def _meta_items(meta_data) -> List[Dict]:
        """Return only usable meta entries (WooCommerce may return empty dicts)."""
        return [
            m for m in (meta_data or [])
            if isinstance(m, dict) and m.get('key')
        ]

    def build_meta_data(self, source_product: Dict, dest_product: Optional[Dict] = None) -> List[Dict]:
        """
        Build meta_data payload for create/update.

        Internal keys (starting with '_') are skipped. On update, existing
        destination meta IDs are mapped by key so values are updated rather
        than duplicated.
        """
        source_metas = {
            m['key']: m.get('value')
            for m in self._meta_items(source_product.get('meta_data'))
            if not str(m['key']).startswith('_')
            and not self.is_volatile_meta(m['key'])
        }

        if dest_product is None:
            return [{'key': k, 'value': v} for k, v in source_metas.items()]

        dest_meta_ids = {
            m['key']: m.get('id')
            for m in self._meta_items(dest_product.get('meta_data'))
        }

        meta_data = []
        for key, value in source_metas.items():
            entry = {'key': key, 'value': value}
            if dest_meta_ids.get(key):
                entry['id'] = dest_meta_ids[key]
            meta_data.append(entry)
        return meta_data

    def build_product_data(self, product: Dict, category_map: Dict[int, int],
                           brand_map: Dict[int, int], sync_price: bool = True,
                           sync_stock: bool = True,
                           price_offset: Optional[Tuple[str, float]] = None) -> Dict:
        """
        Build a full payload for creating a product on the destination site.

        Args:
            product: Source product data
            category_map: Source category ID -> destination category ID
            brand_map: Source brand ID -> destination brand ID
            sync_price: If False, price fields are left untouched
            sync_stock: If False, stock fields are left untouched
            price_offset: Parsed offset (see parse_price_offset) applied to prices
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

        # Price - always send both fields so the destination mirrors the source
        # 1:1, including clearing a stale sale price when the source has none
        if sync_price:
            data['regular_price'] = self.apply_price_offset(product.get('regular_price') or '', price_offset)
            data['sale_price'] = self.apply_price_offset(product.get('sale_price') or '', price_offset)
            data['date_on_sale_from'] = product.get('date_on_sale_from')
            data['date_on_sale_to'] = product.get('date_on_sale_to')

        # Stock
        if sync_stock:
            manage_stock = bool(product.get('manage_stock'))
            data['manage_stock'] = manage_stock
            if manage_stock and product.get('stock_quantity') is not None:
                data['stock_quantity'] = product['stock_quantity']
            data['stock_status'] = product.get('stock_status') or 'instock'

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
                          sync_price: bool, sync_stock: bool,
                          price_offset: Optional[Tuple[str, float]] = None) -> Dict:
        """
        Build an update payload containing only the differing fields.

        Price/stock are only included when the corresponding sync flag is enabled,
        otherwise those fields are left untouched on the destination. When enabled,
        prices are written with the destination offset applied.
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

        # Always include sale price and sale dates so a stale destination
        # discount is cleared when the source has none
        if diff['price'] and sync_price:
            data['regular_price'] = self.apply_price_offset(source_product.get('regular_price') or '', price_offset)
            data['sale_price'] = self.apply_price_offset(source_product.get('sale_price') or '', price_offset)
            data['date_on_sale_from'] = source_product.get('date_on_sale_from')
            data['date_on_sale_to'] = source_product.get('date_on_sale_to')

        if diff['stock'] and sync_stock:
            manage_stock = bool(source_product.get('manage_stock'))
            data['manage_stock'] = manage_stock
            if manage_stock and source_product.get('stock_quantity') is not None:
                data['stock_quantity'] = source_product['stock_quantity']
            data['stock_status'] = source_product.get('stock_status') or 'instock'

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
            # Never send an empty list when the source product does have
            # categories - that would leave the destination product uncategorized.
            if mapped or not source_product.get('categories'):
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
    # UUID matching
    # ------------------------------------------------------------------

    UUID_META_KEY = 'woo_sync_uuid'

    # Per-site analytics/integration state: these change independently on each
    # site (view counters, visit history, basalam sync state) and must never
    # be compared or copied between sites - doing so caused a perpetual
    # "Meta data differs" on every sync.
    VOLATILE_META_EXACT = {'post_views_count', 'ekit_post_views_count', 'woodmart_history_of_visits'}
    VOLATILE_META_PREFIXES = ('sync_basalam_',)

    @classmethod
    def is_volatile_meta(cls, key: str) -> bool:
        """True for meta keys that are per-site state rather than product content."""
        key = str(key)
        if key in cls.VOLATILE_META_EXACT:
            return True
        if key.endswith('_views_count'):
            return True
        return key.startswith(cls.VOLATILE_META_PREFIXES)

    @staticmethod
    def image_name(src: str) -> str:
        """Filename of an image URL, ignoring domain and query string."""
        return src.split('?')[0].rstrip('/').split('/')[-1]

    @classmethod
    def dest_image_matches(cls, source_name: str, dest_name: str) -> bool:
        """
        True if the destination filename is the source name, possibly with
        WordPress suffixes added on re-download (-N collisions, -scaled).

        Each strip step is compared against the source name so real numeric
        parts of filenames (product-6049-1.jpg) are never stripped past.
        """
        for _ in range(6):
            if dest_name == source_name:
                return True
            stripped = re.sub(r'-\d+(?=\.[A-Za-z0-9]+$)', '', dest_name)
            stripped = re.sub(r'-scaled(?=\.[A-Za-z0-9]+$)', '', stripped)
            if stripped == dest_name:
                return False
            dest_name = stripped
        return False

    @classmethod
    def images_match(cls, source_names: List[str], dest_names: List[str]) -> bool:
        """
        Compare image filename lists across the two sites.

        Domains differ between sites, and WordPress renames files on the
        destination during re-download, so a destination filename may be the
        source name plus collision/big-image suffixes.
        """
        if len(source_names) != len(dest_names):
            return False
        return all(
            cls.dest_image_matches(source_name, dest_name)
            for source_name, dest_name in zip(source_names, dest_names)
        )

    @classmethod
    def get_product_uuid(cls, product: Dict) -> Optional[str]:
        """Return the sync UUID meta value for a product, if present."""
        for m in cls._meta_items(product.get('meta_data')):
            if m.get('key') == cls.UUID_META_KEY:
                value = m.get('value')
                return str(value) if value not in (None, '') else None
        return None

    def assign_source_uuids(self, products: List[Dict], dry_run: bool = False) -> Tuple[int, List[Dict]]:
        """
        Ensure every source product carries a unique sync UUID meta field.

        Two kinds of products get (re-)tagged:
        - products missing the UUID meta field entirely
        - products sharing a UUID with another source product - duplicating a
          product on the source copies its meta, so all members of a colliding
          group except the oldest get a fresh UUID

        In dry-run mode UUIDs are only assigned in-memory so the preview
        matches a real run without writing anything.

        Returns:
            (number of products tagged, list of per-product errors)
        """
        missing = [p for p in products if not self.get_product_uuid(p)]

        # Find UUID collisions caused by product duplication copying the meta
        by_uuid: Dict[str, List[Dict]] = {}
        for product in products:
            product_uuid = self.get_product_uuid(product)
            if product_uuid:
                by_uuid.setdefault(product_uuid, []).append(product)
        duplicates = []
        for group in by_uuid.values():
            if len(group) > 1:
                # Keep the oldest product's UUID, re-tag the rest
                group_sorted = sorted(group, key=lambda p: p.get('id') or 0)
                duplicates.extend(group_sorted[1:])
        duplicate_ids = {p.get('id') for p in duplicates}

        to_process = missing + duplicates
        if not to_process:
            return 0, []

        if dry_run:
            for product in to_process:
                existing = next(
                    (m for m in product.get('meta_data', [])
                     if m.get('key') == self.UUID_META_KEY),
                    None,
                )
                if existing is not None:
                    existing['value'] = str(uuid4())
                else:
                    product.setdefault('meta_data', []).append({
                        'key': self.UUID_META_KEY,
                        'value': str(uuid4()),
                    })
            if missing:
                console.print(f"[dim]Would tag {len(missing)} source products with UUIDs[/dim]")
            if duplicates:
                console.print(f"[dim]Would fix {len(duplicates)} products sharing a duplicated UUID[/dim]")
            return len(to_process), []

        console.print(
            f"[cyan]Assigning UUIDs: {len(missing)} new, "
            f"{len(duplicates)} duplicate fixes...[/cyan]"
        )
        assigned = 0
        errors = []
        with Progress(
            TextColumn("[bold cyan]{task.description}"),
            BarColumn(),
            TextColumn("{task.completed}/{task.total} done"),
            console=console,
        ) as progress:
            task = progress.add_task("Tagging", total=len(to_process))
            for product in to_process:
                product_name = product.get('name', '(unnamed)')
                progress.update(task, description=f"Tagging {product_name}")
                new_uuid = str(uuid4())
                try:
                    # Update the existing meta row in place when re-tagging so
                    # the API does not accumulate duplicate keys
                    existing = next(
                        (m for m in product.get('meta_data', [])
                         if m.get('key') == self.UUID_META_KEY),
                        None,
                    )
                    meta_entry = {'key': self.UUID_META_KEY, 'value': new_uuid}
                    if existing is not None and existing.get('id'):
                        meta_entry = {'id': existing['id'], **meta_entry}
                    self.source_client.update_product(
                        product['id'], {'meta_data': [meta_entry]}
                    )

                    # Reflect the change in the in-memory product too, so
                    # matching later in this run sees the new UUID
                    if existing is not None:
                        existing['value'] = new_uuid
                    else:
                        product.setdefault('meta_data', []).append({
                            'key': self.UUID_META_KEY,
                            'value': new_uuid,
                        })

                    assigned += 1
                    if product.get('id') in duplicate_ids:
                        action = "Re-tagged (duplicate UUID)"
                    else:
                        action = "Tagged"
                    progress.console.print(
                        f"  {action}: {product_name} [dim]({new_uuid})[/dim]... [green]✓[/green]"
                    )
                except Exception as e:
                    progress.console.print(
                        f"  Tagging: {product_name}... [red]✗ Error: {str(e)}[/red]"
                    )
                    errors.append({'product': product_name, 'error': str(e)})
                progress.advance(task)

        if missing:
            console.print(f"[green]✓ Tagged {len(missing)} source products with UUIDs[/green]")
        if duplicates:
            console.print(
                f"[green]✓ Fixed {len(duplicates)} products sharing a duplicated UUID[/green]"
            )

        return assigned, errors

    # ------------------------------------------------------------------
    # Comparison / diff
    # ------------------------------------------------------------------

    def compare_products(self, source_products: List[Dict], dest_products: List[Dict]) -> Dict:
        """
        Compare products between source and destination.

        Products are matched by sync UUID first (most reliable), then by SKU,
        then by name. Products without a UUID keep the legacy SKU/name matching.
        """
        dest_by_uuid = {}
        dest_by_sku = {}
        dest_by_name = {}
        # Ignore UUIDs that appear on more than one destination product -
        # matching by them would be ambiguous, so those fall back to sku/name
        uuid_counts: Dict[str, int] = {}
        for product in dest_products:
            product_uuid = self.get_product_uuid(product)
            if product_uuid:
                uuid_counts[product_uuid] = uuid_counts.get(product_uuid, 0) + 1
        for product in dest_products:
            product_uuid = self.get_product_uuid(product)
            if product_uuid and uuid_counts[product_uuid] == 1:
                dest_by_uuid[product_uuid] = product
            sku = product.get('sku', '')
            if sku:
                dest_by_sku[sku.lower()] = product
            name = product.get('name', '').lower()
            if name:
                dest_by_name.setdefault(name, product)

        to_create = []
        existing = []
        matched_by_uuid = 0
        matched_dest_ids = set()
        for source_product in source_products:
            product_uuid = self.get_product_uuid(source_product)
            match = dest_by_uuid.get(product_uuid) if product_uuid else None
            if match is not None:
                matched_by_uuid += 1

            if match is None:
                sku = source_product.get('sku', '')
                if sku and sku.lower() in dest_by_sku:
                    match = dest_by_sku[sku.lower()]
                elif source_product.get('name', '').lower() in dest_by_name:
                    match = dest_by_name[source_product['name'].lower()]

            if match:
                existing.append({'source': source_product, 'destination': match})
                matched_dest_ids.add(match.get('id'))
            else:
                to_create.append(source_product)

        # Destination products no source product matched (candidates for removal)
        to_delete = [p for p in dest_products if p.get('id') not in matched_dest_ids]

        return {
            'total_source': len(source_products),
            'total_destination': len(dest_products),
            'to_create': to_create,
            'existing': existing,
            'matched_by_uuid': matched_by_uuid,
            'to_delete': to_delete,
        }

    def diff_products(self, source_product: Dict, dest_product: Dict,
                      category_map: Dict[int, int], brand_map: Dict[int, int],
                      price_offset: Optional[Tuple[str, float]] = None) -> Dict:
        """
        Compute which field groups differ between a source and destination product.

        Price comparison uses the source price with the destination offset applied,
        so an intentional offset is not reported as a difference on every run.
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

        # Price (source price adjusted by the destination offset, sale dates included)
        expected_regular = self.apply_price_offset(source_product.get('regular_price') or '', price_offset)
        expected_sale = self.apply_price_offset(source_product.get('sale_price') or '', price_offset)
        if (expected_regular != (dest_product.get('regular_price') or '') or
                expected_sale != (dest_product.get('sale_price') or '') or
                (source_product.get('date_on_sale_from') or '') != (dest_product.get('date_on_sale_from') or '') or
                (source_product.get('date_on_sale_to') or '') != (dest_product.get('date_on_sale_to') or '')):
            diff['price'] = True

        # Stock
        if (str(source_product.get('stock_quantity') or '') != str(dest_product.get('stock_quantity') or '') or
                (source_product.get('stock_status') or '') != (dest_product.get('stock_status') or '') or
                bool(source_product.get('manage_stock')) != bool(dest_product.get('manage_stock'))):
            diff['stock'] = True

        # Images (featured + gallery) - compare filenames: sites use different
        # domains and WordPress renames collisions on re-download
        source_imgs = [self.image_name(i.get('src', '')) for i in source_product.get('images', [])]
        dest_imgs = [self.image_name(i.get('src', '')) for i in dest_product.get('images', [])]
        if not self.images_match(source_imgs, dest_imgs):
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

        # Meta data (non-internal keys only, volatile per-site state excluded)
        source_metas = {
            m['key']: m.get('value')
            for m in self._meta_items(source_product.get('meta_data'))
            if not str(m['key']).startswith('_')
            and not self.is_volatile_meta(m['key'])
        }
        dest_metas = {
            m['key']: m.get('value')
            for m in self._meta_items(dest_product.get('meta_data'))
            if not str(m['key']).startswith('_')
            and not self.is_volatile_meta(m['key'])
        }
        if source_metas != dest_metas:
            diff['meta'] = True

        return diff

    # ------------------------------------------------------------------
    # Sync
    # ------------------------------------------------------------------

    @staticmethod
    def prompt_yes_no(message: str, default_yes: bool = False) -> bool:
        """Ask the user a yes/no question, defaulting to No unless default_yes is set."""
        hint = "(Y/n)" if default_yes else "(y/N)"
        try:
            answer = console.input(f"  {message} [bold]{hint}:[/bold] ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return default_yes
        if not answer:
            return default_yes
        if answer in ('y', 'yes'):
            return True
        if answer in ('n', 'no'):
            return False
        return default_yes

    # ------------------------------------------------------------------
    # Price offset
    # ------------------------------------------------------------------

    @staticmethod
    def parse_price_offset(text: str) -> Optional[Tuple[str, float]]:
        """
        Parse a price offset expression for the destination site.

        Accepted forms:
            "" / "0" / "+0" / "-0"  -> None (price kept as-is)
            "-15%" / "+10%"         -> ("percent", amount)
            "+20000" / "-500" / "500" -> ("fixed", amount)

        Returns:
            None when the price should be used as-is, otherwise a
            (mode, amount) tuple where mode is 'percent' or 'fixed'.

        Raises:
            ValueError: If the expression cannot be parsed.
        """
        text = text.strip().replace(' ', '')
        if not text:
            return None

        is_percent = text.endswith('%')
        body = text[:-1] if is_percent else text

        try:
            amount = float(body)
        except ValueError:
            raise ValueError(
                f"Invalid price offset '{text}'. Use -15%, +20000, or 0."
            )

        if amount == 0:
            return None
        return ('percent' if is_percent else 'fixed', amount)

    @staticmethod
    def apply_price_offset(price: str, offset: Optional[Tuple[str, float]]) -> str:
        """Apply a parsed offset to a WooCommerce price string."""
        if not price or offset is None:
            return price
        try:
            value = float(price)
        except ValueError:
            return price

        mode, amount = offset
        if mode == 'percent':
            value = value * (1 + amount / 100)
        else:
            value = value + amount

        if value <= 0:
            return '0'

        # Round the last two digits to 0 (nearest 100, half-up) for prices of
        # 100+, e.g. 14372 -> 14400. Smaller prices keep 2-decimal precision.
        if value >= 100:
            return str(int(value / 100 + 0.5) * 100)

        value = round(value, 2)
        if value == int(value):
            return str(int(value))
        return f"{value:.2f}"

    @staticmethod
    def describe_price_offset(offset: Optional[Tuple[str, float]]) -> str:
        """Human-readable description of a parsed offset."""
        if offset is None:
            return "as-is"
        mode, amount = offset
        if mode == 'percent':
            return f"{amount:+g}%"
        return f"{amount:+g}"

    def prompt_price_offset(self) -> Optional[Tuple[str, float]]:
        """Ask the user for a destination price offset, re-prompting on bad input."""
        console.print(
            "  [cyan]Price offset for destination[/cyan] "
            "[dim](-15% = percent decrease, +20000 = static increase, 0 = keep as-is)[/dim]"
        )
        console.print(
            "[dim]  Prices of 100+ are rounded to the nearest 100 (e.g. 14372 -> 14400)[/dim]"
        )
        while True:
            try:
                raw = console.input("  Enter price offset [bold](default: 0):[/bold] ").strip()
            except (EOFError, KeyboardInterrupt):
                return None
            try:
                return self.parse_price_offset(raw)
            except ValueError as e:
                console.print(f"[red]  {e}[/red]")

    def sync_products(self, dry_run: bool = False, update_existing: bool = False,
                      sync_categories_first: bool = True,
                      sync_price: Optional[bool] = None,
                      sync_stock: Optional[bool] = None,
                      price_offset: Optional[str] = None,
                      price_stock_only: bool = False,
                      uuid_matching: Optional[bool] = None,
                      remove_orphans: Optional[bool] = None) -> Dict:
        """
        Synchronize products from source to destination.

        Args:
            dry_run: If True, only show what would be done without making changes
            update_existing: If True, update existing products with source data
            sync_categories_first: If True, ensure categories exist before syncing products
            sync_price: If None, ask the user whether to sync prices; False leaves prices untouched
            sync_stock: If None, ask the user whether to sync stock (defaults to Yes);
                False leaves stock untouched
            price_offset: Raw offset expression (e.g. "-15%", "+20000"); if None the user is
                asked whenever prices are synced
            price_stock_only: If True, only price and stock fields of existing products are
                synced — no new products are created and no other fields are touched
            uuid_matching: If True, source products missing the sync UUID meta field are
                tagged with one; if None, ask the user (defaults to Yes). Products are
                always matched by UUID first when a UUID is present.
            remove_orphans: If True, destination products with no matching source product
                are deleted; if None, ask the user (defaults to No, dry run previews it).
                Never enabled in price_stock_only mode.

        Returns:
            Dictionary with sync results
        """
        if price_stock_only:
            console.print("[bold blue]Starting price + stock synchronization...[/bold blue]")
        else:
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

        # Price/stock mode: sync both fields on existing products only
        if price_stock_only:
            sync_price = True
            sync_stock = True
            update_existing = True
            sync_categories_first = False

        # Ask whether to sync prices and stock (price/stock prompts skipped in dry run
        # for the yes/no questions, but the offset is still asked so the preview matches)
        if dry_run:
            sync_price = True if sync_price is None else sync_price
            sync_stock = True if sync_stock is None else sync_stock
        else:
            if sync_price is None:
                sync_price = self.prompt_yes_no("Sync product prices from source to destination?")
            if sync_stock is None:
                sync_stock = self.prompt_yes_no(
                    "Sync product stock status and quantity from source to destination?",
                    default_yes=True,
                )

        offset = None
        if sync_price:
            if price_offset is not None:
                offset = self.parse_price_offset(price_offset)
            else:
                offset = self.prompt_price_offset()

        if sync_price:
            price_label = (
                f"[green]will be synced[/green] [dim]({self.describe_price_offset(offset)})[/dim]"
            )
        else:
            price_label = "[yellow]left untouched[/yellow]"

        console.print(
            f"  [cyan]Prices:[/cyan] {price_label} | "
            f"[cyan]Stock:[/cyan] {'[green]will be synced[/green]' if sync_stock else '[yellow]left untouched[/yellow]'}"
        )

        # UUID matching: tag source products missing a UUID (writes to source site)
        if dry_run:
            uuid_matching = True if uuid_matching is None else uuid_matching
        else:
            if uuid_matching is None:
                uuid_matching = self.prompt_yes_no(
                    "Assign UUIDs to source products missing one (for accurate product matching)?",
                    default_yes=True,
                )

        # Removal of destination-only products (destructive - defaults to No)
        if price_stock_only:
            remove_orphans = False
        elif dry_run:
            remove_orphans = True if remove_orphans is None else remove_orphans
        else:
            if remove_orphans is None:
                remove_orphans = self.prompt_yes_no(
                    "Remove products on the destination that don't exist on the source?"
                )

        # Fetch source products and assign UUIDs BEFORE any destination changes,
        # so all source products are tagged first and matching is reliable
        with Progress() as progress:
            task1 = progress.add_task("[cyan]Fetching products from source site...", total=None)
            source_products = self.source_client.get_all_products()
            progress.update(task1, completed=True)

        uuid_assigned = 0
        uuid_errors = []
        if uuid_matching:
            uuid_assigned, uuid_errors = self.assign_source_uuids(source_products, dry_run=dry_run)

        # First writes to the destination start here (category sync)
        if price_stock_only:
            # This mode never touches categories/brands - skip mapping entirely
            category_map = {}
            brand_map = {}
        else:
            # Optionally sync categories first so category mapping is complete
            if sync_categories_first:
                console.print("\n[cyan]Ensuring categories exist on destination...[/cyan]")
                CategorySync(self.source_client, self.destination_client).sync_categories(
                    dry_run=dry_run, update_existing=False
                )

            console.print("\n[cyan]Building category mapping...[/cyan]")
            category_map = self.build_category_map()
            console.print(f"[green]✓ Mapped {len(category_map)} categories[/green]")

            used_categories = {
                c["id"] for p in source_products for c in p.get("categories", [])
            }
            missing_categories = sorted(used_categories - set(category_map))
            if missing_categories:
                names = {c["id"]: c["name"] for c in self.source_client.get_all_categories()}
                details = ", ".join(
                    f'{cid} ({names.get(cid, "?")})' for cid in missing_categories
                )
                console.print(
                    f"[red]❌ {len(missing_categories)} source categories have no destination "
                    f"mapping: {details}[/red]"
                )
                console.print(
                    "[yellow]Run Taxonomy Mirror → Apply Structure first, then retry. "
                    "Nothing was written to destination products.[/yellow]"
                )
                return {"error": "unmapped categories", "missing": missing_categories}

            console.print("[cyan]Building brand mapping...[/cyan]")
            brand_map = self.build_brand_map()
            if brand_map:
                console.print(f"[green]✓ Mapped {len(brand_map)} brands[/green]")
            else:
                console.print("[dim]No brands found/feature not enabled - skipping brands[/dim]")

        # Fetch destination products (read-only) for comparison
        with Progress() as progress:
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
            'removed': [],
            'errors': uuid_errors,
            'uuid_assigned': uuid_assigned,
        }

        # Create new products
        if comparison['to_create'] and price_stock_only:
            console.print(
                f"\n[dim]Price/stock mode: {len(comparison['to_create'])} new products "
                f"on destination will not be created[/dim]"
            )

        if comparison['to_create'] and not price_stock_only:
            console.print(f"\n[bold yellow]Creating {len(comparison['to_create'])} new products:[/bold yellow]")

            with Progress(
                TextColumn("[bold cyan]{task.description}"),
                BarColumn(),
                TextColumn("{task.completed}/{task.total} done"),
                console=console,
            ) as progress:
                task = progress.add_task("Creating", total=len(comparison['to_create']))

                for product in comparison['to_create']:
                    product_name = product.get('name', '(unnamed)')
                    progress.update(task, description=f"Creating {product_name}")

                    product_data = self.build_product_data(
                        product, category_map, brand_map, sync_price, sync_stock, offset
                    )
                    sku_info = f" (SKU: {product_data['sku']})" if product_data.get('sku') else ""

                    if not dry_run:
                        try:
                            created = self.destination_client.create_product(product_data)
                            results['created'].append(created)
                            progress.console.print(f"  Creating: {product_name}[dim]{sku_info}[/dim]... [green]✓[/green]")
                        except Exception as e:
                            progress.console.print(f"  Creating: {product_name}[dim]{sku_info}[/dim]... [red]✗ Error: {str(e)}[/red]")
                            results['errors'].append({
                                'product': product_name,
                                'error': str(e)
                            })
                    else:
                        progress.console.print(f"  [dim]Would create: {product_name}{sku_info}[/dim]")

                    progress.advance(task)

        # Update existing products if requested
        if update_existing and comparison['existing']:
            console.print(f"\n[bold yellow]Updating {len(comparison['existing'])} existing products:[/bold yellow]")

            with Progress(
                TextColumn("[bold cyan]{task.description}"),
                BarColumn(),
                TextColumn("{task.completed}/{task.total} done"),
                console=console,
            ) as progress:
                task = progress.add_task("Updating", total=len(comparison['existing']))

                for pair in comparison['existing']:
                    source_product = pair['source']
                    dest_product = pair['destination']
                    product_name = source_product.get('name', '(unnamed)')
                    progress.update(task, description=f"Updating {product_name}")

                    diff = self.diff_products(
                        source_product, dest_product, category_map, brand_map, offset
                    )
                    if price_stock_only:
                        # Only price and stock may change in this mode
                        for key in ('basic', 'image', 'categories', 'brands', 'meta'):
                            diff[key] = False
                    if not any(diff.values()):
                        progress.advance(task)
                        continue

                    if not dry_run:
                        progress.console.print(f"  Differences found for '{product_name}':")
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
                                progress.console.print(f"    [dim]- {labels[key]} differs[/dim]")

                    if diff['price'] and not sync_price:
                        progress.console.print(f"    [dim]~ Price differs ({source_product.get('regular_price')} vs {dest_product.get('regular_price')}) - left untouched[/dim]")

                    if diff['stock'] and not sync_stock:
                        progress.console.print(f"    [dim]~ Stock differs ({source_product.get('stock_quantity')} vs {dest_product.get('stock_quantity')}) - left untouched[/dim]")

                    update_data = self.build_update_data(
                        diff, source_product, dest_product, category_map, brand_map,
                        sync_price, sync_stock, offset
                    )

                    if not update_data:
                        progress.console.print(f"  [dim]Skipping '{product_name}' - no changes accepted[/dim]")
                        results['skipped'].append(product_name)
                        progress.advance(task)
                        continue

                    if not dry_run:
                        try:
                            updated = self.destination_client.update_product(dest_product['id'], update_data)
                            results['updated'].append(updated)
                            progress.console.print(f"  Updating: {product_name}... [green]✓[/green]")
                        except Exception as e:
                            progress.console.print(f"  Updating: {product_name}... [red]✗ Error: {str(e)}[/red]")
                            results['errors'].append({
                                'product': product_name,
                                'error': str(e)
                            })
                    else:
                        progress.console.print(f"  [dim]Would update: {product_name}[/dim]")

                    progress.advance(task)

        # Remove destination products that no longer exist on the source
        if comparison.get('to_delete'):
            orphans = comparison['to_delete']
            if remove_orphans:
                console.print(f"\n[bold yellow]Removing {len(orphans)} products not in source:[/bold yellow]")
                with Progress(
                    TextColumn("[bold cyan]{task.description}"),
                    BarColumn(),
                    TextColumn("{task.completed}/{task.total} done"),
                    console=console,
                ) as progress:
                    task = progress.add_task("Removing", total=len(orphans))
                    for product in orphans:
                        product_name = product.get('name', '(unnamed)')
                        progress.update(task, description=f"Removing {product_name}")
                        if not dry_run:
                            try:
                                self.destination_client.delete_product(product['id'])
                                results['removed'].append(product)
                                progress.console.print(f"  Removing: {product_name}... [green]✓[/green]")
                            except Exception as e:
                                progress.console.print(f"  Removing: {product_name}... [red]✗ Error: {str(e)}[/red]")
                                results['errors'].append({
                                    'product': product_name,
                                    'error': str(e)
                                })
                        else:
                            progress.console.print(f"  [dim]Would remove: {product_name}[/dim]")
                        progress.advance(task)
            else:
                console.print(
                    f"\n[dim]{len(orphans)} products on destination are not in source - left untouched[/dim]"
                )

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
        table.add_row("Matched by UUID", str(comparison.get('matched_by_uuid', 0)))
        if comparison.get('to_delete'):
            table.add_row("Extra on Destination", str(len(comparison['to_delete'])))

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
        if results.get('uuid_assigned'):
            table.add_row("Source Products UUID-Tagged", str(results['uuid_assigned']))
        if 'removed' in results:
            table.add_row("Products Removed", str(len(results.get('removed', []))))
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
                    for m in self._meta_items(product.get('meta_data'))
                    if not str(m.get('key', '')).startswith('_')
                ]
            })

        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)

        console.print(f"[green]✓ Exported {len(export_data)} products to {filename}[/green]")

        return export_data
