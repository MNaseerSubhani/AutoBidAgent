from configs.api_keys import *

# Heartbeat file for /status in Telegram (relative to cwd)
HEARTBEAT_PATH = os.environ.get("HEARTBEAT_PATH", "database/heartbeat.txt")
HEARTBEAT_STALE_SEC = int(os.environ.get("HEARTBEAT_STALE_SEC", "120"))

ALLOWED_CURR = {'USD', 'EUR', 'AUD', 'GBP', 'CAD'}





AUTO_BID = False  # keep False for safety

MIN_SCORE = 75
SEARCH_INTERVAL  = 15   #in minutes 

# EXCLUDE_CONT = {'PK', 'IN', 'BD', 'PH', 'NG'}

ALLOWED_CONT = {'US', 'GB', 'CA', 'AU', 'DE', 'FR', 'SE', 'CH', 'NL', 'AE', 'SA', 'SG'}

PROJECT_AGE = 5    #in hours
SEARCH_QUERY = 'python'
LIMIT = 20
MIN_PRICE = 100   #in USD

MAX_BID_ON_PROJECT = 40    