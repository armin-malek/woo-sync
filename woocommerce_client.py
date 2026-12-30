"""
WooCommerce API client for interacting with WooCommerce sites.
"""
import time
import uuid
from typing import Dict, List, Optional, Union

from woocommerce import API

from sites_db import Site, SitesDB, resolve_site

DEFAULT_PER_PAGE = 20


def _read_batch(response, label: str) -> Optional[List[dict]]:
    """Return the JSON list payload, or None for an empty 200 body."""
    text = (response.text or "").strip() if response is not None else ""
    if not text:
        return None
    try:
        data = response.json()
    except ValueError:
        raise Exception(f"Invalid JSON from {label}: {text[:200]}")
    if not isinstance(data, list):
        raise Exception(f"Unexpected response from {label}: {text[:200]}")
    return data


class WooCommerceClient:
    """Client for interacting with a WooCommerce site stored in sites.db."""

    def __init__(self, site: Union[Site, int, str]):
        """
        Initialize the WooCommerce client for a configured site.

        Args:
            site: Site object, site ID, site name or domain from sites.db
        """
        resolved = resolve_site(site)
        self.site = resolved
        self.site_id = resolved.id
        self.site_name = resolved.name
        self.domain = resolved.domain
        self.consumer_key = resolved.consumer_key
        self.consumer_secret = resolved.consumer_secret

        self.api = API(
            url=self.domain,
            consumer_key=self.consumer_key,
            consumer_secret=self.consumer_secret,
            version="wc/v3",
            timeout=30
        )

    def get_categories(self, per_page=DEFAULT_PER_PAGE, page=1):
        """
        Get product categories from WooCommerce.
        
        Args:
            per_page: Number of categories per page
            page: Page number
            
        Returns:
            List of categories
        """
        response = self.api.get("products/categories", params={
            "per_page": per_page,
            "page": page
        })
        
        if response.status_code == 200:
            return _read_batch(response, "products/categories") or []
        else:
            raise Exception(f"Failed to get categories: {response.status_code} - {response.text}")
    
    def get_all_categories(self, per_page=DEFAULT_PER_PAGE):
        """
        Get all product categories with pagination.
        
        Returns:
            List of all categories
        """
        all_categories = []
        page = 1
        
        while True:
            categories = self.get_categories(per_page=per_page, page=page)
            if not categories:
                break
                
            all_categories.extend(categories)
            
            # Check if we got fewer items than requested (end of data)
            if len(categories) < per_page:
                break
                
            page += 1
        
        return all_categories
    
    def create_category(self, category_data):
        """
        Create a new product category.
        
        Args:
            category_data: Dictionary with category data
            
        Returns:
            Created category data
        """
        response = self.api.post("products/categories", category_data)
        
        if response.status_code in [200, 201]:
            return response.json()
        else:
            raise Exception(f"Failed to create category: {response.status_code} - {response.text}")
    
    def update_category(self, category_id, category_data):
        """
        Update an existing product category.
        
        Args:
            category_id: ID of category to update
            category_data: Dictionary with updated category data
            
        Returns:
            Updated category data
        """
        response = self.api.put(f"products/categories/{category_id}", category_data)
        
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to update category: {response.status_code} - {response.text}")
    
    def delete_category(self, category_id):
        """
        Delete a product category.
        
        Args:
            category_id: ID of category to delete
            
        Returns:
            True if successful
        """
        response = self.api.delete(f"products/categories/{category_id}", params={"force": True})
        
        if response.status_code == 200:
            return True
        else:
            raise Exception(f"Failed to delete category: {response.status_code} - {response.text}")
    
    def get_brands(self, per_page=DEFAULT_PER_PAGE, page=1):
        """
        Get product brands (requires Product Brands feature).
        
        Args:
            per_page: Number of brands per page
            page: Page number
            
        Returns:
            List of brands
        """
        response = self.api.get("products/brands", params={"per_page": per_page, "page": page})
        
        if response.status_code == 200:
            return _read_batch(response, "products/brands") or []
        else:
            raise Exception(f"Failed to get brands: {response.status_code} - {response.text}")
    
    def get_all_brands(self, per_page=DEFAULT_PER_PAGE):
        """
        Get all product brands with pagination.
        
        Returns:
            List of all brands
        """
        all_brands = []
        page = 1
        
        while True:
            try:
                brands = self.get_brands(per_page=per_page, page=page)
            except Exception:
                # Brands feature not enabled on this site
                return []
            
            if not brands:
                break
                
            all_brands.extend(brands)
            
            if len(brands) < per_page:
                break
                
            page += 1
        
        return all_brands
    
    def get_products(self, per_page=DEFAULT_PER_PAGE, page=1, **filters):
        """
        Get products from WooCommerce.
        
        Args:
            per_page: Number of products per page
            page: Page number
            filters: Additional query filters (status, type, sku, etc.)
            
        Returns:
            List of products
        """
        params = {"per_page": per_page, "page": page}
        params.update(filters)
        response = self.api.get("products", params=params)
        
        if response.status_code == 200:
            return _read_batch(response, "products") or []
        else:
            raise Exception(f"Failed to get products: {response.status_code} - {response.text}")
    
    def get_all_products(self, status="any", **filters):
        """
        Get all products with pagination.
        
        Args:
            status: Product status filter ('any', 'publish', 'draft', etc.)
            filters: Additional query filters
            
        Returns:
            List of all products
        """
        all_products = []
        page = 1
        params = {"status": status}
        params.update(filters)
        page_size = int(params.get("per_page", DEFAULT_PER_PAGE))
        
        while True:
            products = self.get_products(page=page, **params)
            if not products:
                break

            products = self._repair_meta_data(products, page, params)
            all_products.extend(products)
            
            # Check if we got fewer items than requested (end of data)
            if len(products) < page_size:
                break
                
            page += 1
        
        return all_products

    def fetch_all(self, endpoint, extra: Optional[Dict] = None,
                  per_page: int = DEFAULT_PER_PAGE, retries: int = 3) -> List[dict]:
        """Fetch every page of a WooCommerce collection endpoint.

        Some hosts reply with HTTP 200 and an empty body when ``per_page`` is
        too large. When that happens on the first page, retry with progressively
        smaller page sizes before giving up. An empty body on later pages is
        treated as the end of the collection.
        """
        items: List[dict] = []
        page = 1
        page_size = int(per_page)
        while True:
            params = {"per_page": page_size, "page": page, "orderby": "id",
                      "order": "asc", "_cb": uuid.uuid4().hex}
            if extra:
                params.update(extra)
            response = None
            for attempt in range(retries):
                try:
                    response = self.api.get(endpoint, params=params)
                    break
                except Exception as exc:
                    if attempt == retries - 1:
                        raise Exception(f"GET {endpoint} failed after retries: {exc}")
                    time.sleep(2 * (attempt + 1))
            if response.status_code != 200:
                raise Exception(
                    f"GET {endpoint} failed: {response.status_code} {response.text[:200]}"
                )
            batch = _read_batch(response, f"GET {endpoint}")
            if batch is None:
                if page > 1:
                    break
                smaller = [size for size in (10, 5, 1) if size < page_size]
                if smaller:
                    page_size = smaller[0]
                    continue
                raise Exception(f"GET {endpoint} returned an empty body on page 1")
            if not batch:
                break
            items.extend(batch)
            if len(batch) < page_size:
                break
            page += 1
        return items

    @staticmethod
    def _meta_data_is_malformed(products):
        """True when WooCommerce returned broken meta entries (e.g. ``{}``)."""
        for product in products:
            meta = product.get('meta_data') or []
            if any(
                not isinstance(item, dict) or not item.get('key')
                for item in meta
            ):
                return True
        return False

    def _repair_meta_data(self, products, page, params):
        """
        Some products make WooCommerce blank out meta_data for an entire
        collection response. Re-requesting only ``id,meta_data`` returns the
        correct metadata for every product on that page.
        """
        if not self._meta_data_is_malformed(products):
            return products
        meta_params = dict(params)
        meta_params.pop("page", None)
        meta_params["_fields"] = "id,meta_data"
        meta_products = self.get_products(page=page, **meta_params)
        meta_by_id = {
            p.get('id'): p.get('meta_data') or []
            for p in meta_products
            if p.get('id') is not None
        }
        for product in products:
            repaired = meta_by_id.get(product.get('id'))
            if repaired is not None:
                product['meta_data'] = repaired
        return products
    
    def create_product(self, product_data):
        """
        Create a new product.
        
        Args:
            product_data: Dictionary with product data
            
        Returns:
            Created product data
        """
        response = self.api.post("products", product_data)
        
        if response.status_code in [200, 201]:
            return response.json()
        else:
            raise Exception(f"Failed to create product: {response.status_code} - {response.text}")
    
    def update_product(self, product_id, product_data):
        """
        Update an existing product.
        
        Args:
            product_id: ID of product to update
            product_data: Dictionary with updated product data
            
        Returns:
            Updated product data
        """
        response = self.api.put(f"products/{product_id}", product_data)
        
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to update product: {response.status_code} - {response.text}")
    
    def delete_product(self, product_id):
        """
        Delete a product.
        
        Args:
            product_id: ID of product to delete
            
        Returns:
            True if successful
        """
        response = self.api.delete(f"products/{product_id}", params={"force": True})
        
        if response.status_code == 200:
            return True
        else:
            raise Exception(f"Failed to delete product: {response.status_code} - {response.text}")
    
    def test_connection(self):
        """
        Test the API connection.
        
        Returns:
            True if connection successful
        """
        try:
            response = self.api.get("products/categories", params={"per_page": 1})
            return response.status_code == 200
        except Exception:
            return False


def client_for(site: Union[Site, int, str, WooCommerceClient], db: SitesDB = None) -> WooCommerceClient:
    """Return a WooCommerceClient for a Site, site reference or an existing client."""
    if isinstance(site, WooCommerceClient):
        return site
    if site is None:
        raise ValueError("A site is required (pass a site name, ID or Site object)")
    return WooCommerceClient(resolve_site(site, db=db) if not isinstance(site, Site) else site)