from configs.api_keys import *

ALLOWED_CURR = {'USD', 'EUR', 'AUD', 'GBP', 'CAD'}



AUTO_BID = True  # keep False for safety

MIN_SCORE = 85
SEARCH_INTERVAL  = 30   #in minutes 

# EXCLUDE_CONT = {'PK', 'IN', 'BD', 'PH', 'NG'}

ALLOWED_CONT = {'US', 'GB', 'CA', 'AU', 'DE', 'FR', 'SE', 'CH', 'NL', 'AE', 'SA', 'SG'}

PROJECT_AGE = 5    #in hours
SEARCH_QUERY = 'python data analysis computer vision deep learning yolo'
LIMIT = 20
MIN_PRICE = 100   #in USD

MAX_BID_ON_PROJECT = 20    

# ====================== Dashboard ======================
DASHBOARD_HTML_PATH = os.environ.get("DASHBOARD_HTML_PATH", "dashboard.html")
DASHBOARD_TXT_PATH = os.environ.get("DASHBOARD_TXT_PATH", "dashboard.txt")
BIDS_LOG_PATH = os.environ.get("BIDS_LOG_PATH", "bids_log.txt")

# ====================== Retry policy ======================
RETRY_DELAY_SEC = int(os.environ.get("RETRY_DELAY_SEC", "900"))  # 15 minutes
RETRY_BATCH_SIZE = int(os.environ.get("RETRY_BATCH_SIZE", "5"))
MAX_RETRIES = int(os.environ.get("MAX_RETRIES", "10"))