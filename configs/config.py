import os

FREELANCER_TOKEN = os.environ.get("FREELANCER_TOKEN", "xc6qnmDAMcVcndDkbsrOsLI2YDaOoN ")
GEMINI_KEY = os.environ.get("GEMINI_KEY", "AIzaSyD055PyOjKcBQxLaKFLUTvLeOB0qNEph1g")
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "6367003746:AAGblYEFcPRWR7q_suIo062_9dn3nSzglWA")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "-975620546&text=")

# Heartbeat file for /status in Telegram (relative to cwd)
HEARTBEAT_PATH = os.environ.get("HEARTBEAT_PATH", "database/heartbeat.txt")
HEARTBEAT_STALE_SEC = int(os.environ.get("HEARTBEAT_STALE_SEC", "120"))

ALLOWED_CURR = {'USD', 'EUR', 'AUD', 'GBP', 'CAD'}





AUTO_BID = False  # keep False for safety

MIN_SCORE = 75
SEARCH_INTERVAL  = 15   #in minutes 

EXCLUDE_CONT = {'PK', 'IN', 'BD', 'PH', 'NG'}

ALLOWED_CONT = {'US', 'GB', 'CA', 'AU', 'DE', 'FR', 'SE', 'CH', 'NL', 'AE', 'SA', 'SG'}

PROJECT_AGE = 5    #in hours
SEARCH_QUERY = 'python'
LIMIT = 20
MIN_PRICE = 100   #in USD

MAX_BID_ON_PROJECT = 40    