import os
from dotenv import load_dotenv

# Load secrets from `.env` (if present) before reading env vars.

FREELANCER_TOKEN = os.environ.get("FREELANCER_TOKEN", "PASTE_FREELANCER_TOKEN")
GEMINI_KEY = os.environ.get("GOOGLE_API_KEY", "PASTE_GEMINI_KEY")
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "PASTE_TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "PASTE_TELEGRAM_CHAT_ID")