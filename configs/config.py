from configs.api_keys import *

ALLOWED_CURR = {'USD', 'EUR', 'AUD', 'GBP', 'CAD'}
MIN_PRICE = 100   #in USD

AUTO_BID = True  # keep False for safety
MIN_SCORE = 85
SEARCH_INTERVAL  = 30   #in minutes 
ALLOWED_CONT = {'US', 'GB', 'DE', 'FR', 'SE', 'CH', 'NL', 'AU', 'SA', 'SG', 'UK', 'EU', 'CA'}

# EXCLUDE_CONT = {'PK', 'IN', 'BD', 'PH', 'NG'}



PROJECT_AGE = 10    #in hours
SEARCH_QUERY = 'python'
LIMIT = 200


MAX_BID_ON_PROJECT = 50    

# ====================== Dashboard ======================
DASHBOARD_HTML_PATH = os.environ.get("DASHBOARD_HTML_PATH", "dashboard.html")
DASHBOARD_TXT_PATH = os.environ.get("DASHBOARD_TXT_PATH", "dashboard.txt")
BIDS_LOG_PATH = os.environ.get("BIDS_LOG_PATH", "bids_log.txt")
# HTTP server for dashboard (0 = disabled). In Docker, map this port to the host (e.g. 8080:8080).
DASHBOARD_PORT = int(os.environ.get("DASHBOARD_PORT", "8080"))

# ====================== Retry policy ======================
RETRY_DELAY_SEC = int(os.environ.get("RETRY_DELAY_SEC", "900"))  # 15 minutes
RETRY_BATCH_SIZE = int(os.environ.get("RETRY_BATCH_SIZE", "5"))
MAX_RETRIES = int(os.environ.get("MAX_RETRIES", "10"))
