from configs.api_keys import *

ALLOWED_CURR = {'USD', 'EUR', 'AUD', 'GBP', 'CAD'}


AUTO_BID = True  # keep False for safety
MIN_SCORE = 85
BID_MULTIPLIER = 0.9  # fraction of project budget maximum used when placing bids
MIN_BID_AMOUNT = 2  # Freelancer API minimum bid (USD and most currencies)
SEARCH_INTERVAL  = 30   #in minutes 
ALLOWED_CONT = {'US', 'GB', 'DE', 'FR', 'SE', 'CH', 'NL', 'AU', 'SA', 'SG', 'UK', 'EU', 'CA'}

# EXCLUDE_CONT = {'PK', 'IN', 'BD', 'PH', 'NG'}



PROJECT_AGE = 20    #in hours
SEARCH_QUERY = 'python'  # legacy; browser search uses SEARCH_URL
# Logged-in Chrome search (skills/languages filters). Requires Chrome with --remote-debugging-port=9222
SEARCH_URL = os.environ.get(
    "SEARCH_URL",
    "https://www.freelancer.com/search/projects?projectSkills=292,1558,1601,2935&projectLanguages=en",
)
def _default_chrome_cdp_url() -> str:
    explicit = os.environ.get("CHROME_CDP_URL")
    if explicit:
        return explicit
    # Inside Docker, localhost is the container — Chrome runs on the host.
    if os.path.exists("/.dockerenv"):
        return "http://host.docker.internal:9222"
    return "http://localhost:9222"


CHROME_CDP_URL = _default_chrome_cdp_url()
AUTO_LAUNCH_CHROME = os.environ.get("AUTO_LAUNCH_CHROME", "true").strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}
CHROME_LAUNCH_TIMEOUT_SEC = int(os.environ.get("CHROME_LAUNCH_TIMEOUT_SEC", "30"))
BROWSER_SEARCH_TIMEOUT_MS = int(os.environ.get("BROWSER_SEARCH_TIMEOUT_MS", "60000"))
LIMIT = 200


MAX_BID_ON_PROJECT = 100    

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
