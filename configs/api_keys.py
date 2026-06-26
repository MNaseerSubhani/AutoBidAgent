import os

from dotenv import load_dotenv

# Load project-root `.env` before reading secrets (works for `python app.py` and imports).
load_dotenv()


def _require(name: str) -> str:
    val = (os.environ.get(name) or "").strip()
    if not val:
        raise RuntimeError(
            f"Missing required environment variable {name}. "
        )
    return val


FREELANCER_TOKEN = _require("FREELANCER_TOKEN")
GEMINI_KEY = _require("GOOGLE_API_KEY")
os.environ["GOOGLE_API_KEY"] = GEMINI_KEY

