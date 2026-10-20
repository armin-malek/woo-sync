"""
WooCommerce API client for interacting with WooCommerce sites.
"""
import os
from woocommerce import API
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class WooCommerceClient:
    """Client for interacting with WooCommerce API."""
    
    def __init__(self, site_number: int):
        """
        Initialize WooCommerce client for a specific site.
        
        Args:
            site_number: 1 or 2 to select which site to connect to
        """
        if site_number not in [1, 2]:
            raise ValueError("site_number must be 1 or 2")
            
        self.site_number = site_number
        self.domain = os.getenv(f"SITE_{site_number}_DOMAIN")
        self.consumer_key = os.getenv(f"SITE_{site_number}_CONSUMER_KEY")
        self.consumer_secret = os.getenv(f"SITE_{site_number}_CONSUMER_SECRET")
        
        if not all([self.domain, self.consumer_key, self.consumer_secret]):
            raise ValueError(f"Missing environment variables for SITE_{site_number}")
        
        self.api = API(
            url=self.domain,
            consumer_key=self.consumer_key,
            consumer_secret=self.consumer_secret,
            version="wc/v3",
            timeout=30
        )
    
    def get_categories(self, per_page=100, page=1):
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
            return response.json()
        else:
            raise Exception(f"Failed to get categories: {response.status_code} - {response.text}")
    
    def get_all_categories(self):
        """
        Get all product categories with pagination.
        
        Returns:
            List of all categories
        """
        all_categories = []
        page = 1
        
        while True:
            categories = self.get_categories(page=page)
            if not categories:
                break
                
            all_categories.extend(categories)
            
            # Check if we got fewer items than requested (end of data)
            if len(categories) < 100:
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
    
    def get_brands(self, per_page=100, page=1):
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
            return response.json()
        else:
            raise Exception(f"Failed to get brands: {response.status_code} - {response.text}")
    
    def get_all_brands(self):
        """
        Get all product brands with pagination.
        
        Returns:
            List of all brands
        """
        all_brands = []
        page = 1
        
        while True:
            try:
                brands = self.get_brands(page=page)
            except Exception:
                # Brands feature not enabled on this site
                return []
            
            if not brands:
                break
                
            all_brands.extend(brands)
            
            if len(brands) < 100:
                break
                
            page += 1
        
        return all_brands
    
    def get_products(self, per_page=100, page=1, **filters):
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
            return response.json()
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
        
        while True:
            products = self.get_products(page=page, **params)
            if not products:
                break
                
            all_products.extend(products)
            
            # Check if we got fewer items than requested (end of data)
            if len(products) < 100:
                break
                
            page += 1
        
        return all_products
    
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