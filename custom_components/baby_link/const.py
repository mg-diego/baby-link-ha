"""Constants for the Baby Link integration."""
from datetime import timedelta

DOMAIN = "baby_link"
CONF_API_URL = "api_url"
CONF_BABY_ID = "baby_id"
CONF_API_KEY = "api_key"

DEFAULT_NAME = "Baby Link"
DEFAULT_API_URL = "https://baby-link-production.up.railway.app"
API_KEY_HEADER = "X-API-Key"
REQUEST_TIMEOUT = 10
SCAN_INTERVAL = timedelta(seconds=60)
