# WooCommerce Category Sync CLI

A Python CLI tool to synchronize product categories between two WooCommerce sites.

## Features

- ✅ Sync product categories from Site 1 to Site 2
- ✅ Dry run mode to preview changes
- ✅ Update existing categories with source data
- ✅ Export categories to JSON file
- ✅ Compare categories between sites
- ✅ Test API connections
- ✅ Beautiful console output with rich formatting

## Installation

1. Clone or download this repository
2. Install dependencies:

```bash
pip install -r requirements.txt
```

## Configuration

Edit the `.env` file with your WooCommerce API credentials:

```env
SITE_1_DOMAIN="https://your-source-site.com"
SITE_1_CONSUMER_KEY="your_consumer_key_here"
SITE_1_CONSUMER_SECRET="your_consumer_secret_here"
SITE_2_DOMAIN="https://your-destination-site.com"
SITE_2_CONSUMER_KEY="your_consumer_key_here"
SITE_2_CONSUMER_SECRET="your_consumer_secret_here"
```

**Note:** Make sure your WooCommerce API keys have read/write permissions for products/categories.

## Usage

### Show help and available commands:
```bash
python woo_sync.py --help
```

### Show site information and test connections:
```bash
python woo_sync.py info
```

### Test connection to a specific site:
```bash
python woo_sync.py test-connection --site 1
python woo_sync.py test-connection --site 2
```

### List categories from a site:
```bash
python woo_sync.py list-categories --site 1
python woo_sync.py list-categories --site 2
```

### Compare categories between sites:
```bash
python woo_sync.py compare
```

### Export categories from Site 1 to JSON:
```bash
python woo_sync.py export --filename my_categories.json
```

### Sync categories (main command):
```bash
# Dry run - show what would be done without making changes
python woo_sync.py sync --dry-run

# Actual sync - create new categories
python woo_sync.py sync

# Sync and update existing categories
python woo_sync.py sync --update-existing

# Dry run with updates
python woo_sync.py sync --dry-run --update-existing
```

## How It Works

1. **Source Site (Site 1)**: `https://niniyeto.ir`
2. **Destination Site (Site 2)**: `https://mrkhareji.ir`

The tool:
1. Fetches all categories from both sites
2. Compares categories by name and slug
3. Creates categories that exist in Site 1 but not in Site 2
4. Optionally updates existing categories with description and display settings from Site 1
5. Provides detailed output of what was changed

## Safety Features

- **Dry Run Mode**: Preview changes before applying them
- **No Deletion**: The tool only creates/updates categories, never deletes
- **Error Handling**: Errors are caught and displayed without stopping the entire process
- **Connection Testing**: Verifies API connections before proceeding

## Development

### Project Structure
```
woo-sync/
├── .env                    # API credentials (keep secret!)
├── requirements.txt        # Python dependencies
├── woo_sync.py            # Main CLI script
├── woocommerce_client.py  # WooCommerce API client
├── category_sync.py       # Category synchronization logic
└── README.md             # This file
```

### Adding New Features
To extend this tool:

1. Add new commands to `woo_sync.py`
2. Extend `WooCommerceClient` class for additional API endpoints
3. Update `CategorySync` class for new synchronization logic

## Troubleshooting

### Common Issues

1. **Connection Failed**: Check your API credentials and make sure they have correct permissions
2. **SSL Certificate Issues**: Some WooCommerce sites might have SSL issues. You may need to disable SSL verification in development (not recommended for production)
3. **Rate Limiting**: WooCommerce API has rate limits. If you have many categories, the tool handles pagination automatically
4. **Missing Categories**: Ensure your WooCommerce site has the REST API enabled and categories endpoint is accessible

### Debug Mode
For debugging, you can add `--verbose` flag to see more detailed output (implement as needed).

## Security Notes

- Keep your `.env` file secure and never commit it to version control
- Use read-only API keys if you only need to export data
- Regularly rotate your API keys
- The `.env` file is included in `.gitignore` by default

## License

This tool is provided as-is. Use responsibly and test in a staging environment before running on production sites.