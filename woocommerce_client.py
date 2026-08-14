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