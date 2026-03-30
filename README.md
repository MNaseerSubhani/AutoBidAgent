# AutoBidAgent

Python agent that searches [Freelancer.com](https://www.freelancer.com) for fixed-price projects matching your filters, scores each new project with **Google Gemini** against your portfolio text (RAG), optionally drafts a proposal, notifies you on **Telegram**, and can optionally place bids automatically.

---

## What it does (flow)

1. **Search** — Uses the Freelancer API with filters (currency, country, project age, bid count, etc.; see `configs/config.py`).
2. **Deduplicate** — Skips projects already stored in SQLite (`database/freelancer_projects.db`).
3. **Enrich** — Loads full project description via the API.
4. **RAG** — Embeds the job text and retrieves similar chunks from `assets/context.txt` (FAISS + Gemini embeddings).
5. **Decide** — Gemini returns YES/NO and a 0–100 score; if below `MIN_SCORE`, the project is skipped.
6. **Notify** — Sends an HTML message to Telegram with score, suggested bid amount, and proposal draft.
7. **Optional auto-bid** — If `AUTO_BID` is true, calls the Freelancer API to place a bid (use with care).

A **heartbeat** file (`database/heartbeat.txt`) and a background **Telegram bot** thread support `/status` and runtime config overrides.

---

## Prerequisites

| Requirement | Purpose |
|-------------|---------|
| **Python 3.10+** (3.11+ recommended) | Runtime |
| **Freelancer.com OAuth token** | API access (`freelancersdk`) |
| **Google AI (Gemini) API key** | Chat model + embeddings (`langchain-google-genai`) |
| **Telegram Bot token** | Notifications + command bot |
| **Telegram chat ID** | Where alerts are sent; should match the bot’s allowed chat for commands |

You also need the project assets:

- `assets/context.txt` — Your portfolio / past work text used for retrieval (required at import time for `src/rag.py`).

---

## Step 1 — Clone and enter the project

```bash
git clone <your-repo-url>
cd AutoBidAgent
```

Use the repository root as the **working directory** when you run the app (paths like `assets/` and `database/` are relative).

---

## Step 2 — Create a virtual environment

**Linux / macOS:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

---

## Step 3 — Install dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

If startup fails with missing modules, install the usual LangChain companions (they are often pulled in automatically):

```bash
pip install langchain-core langchain-text-splitters
```

---

## Step 4 — Freelancer API token

1. Log in to [Freelancer.com](https://www.freelancer.com) and open the [developer / API](https://www.freelancer.com/api) area (create a developer app if required).
2. Obtain an **OAuth token** usable with the official Python SDK (`freelancersdk`).

You will pass this as `FREELANCER_TOKEN` (see Step 6). The app uses it in `src/freelancer.py` via `Session(oauth_token=...)`.

---

## Step 5 — Google Gemini API key

1. Open [Google AI Studio](https://aistudio.google.com/) (or your Google Cloud / Gemini setup).
2. Create an API key with access to the models your code expects.

The code reads `GEMINI_KEY` / `GOOGLE_API_KEY` from your `.env` (and sets `GOOGLE_API_KEY` for the Google LangChain SDK in `src/brain.py` and `src/rag.py`).

**Model names in this repo** (if Google deprecates or renames them, update in code):

- Chat: `gemini-3.1-flash-lite-preview` — `src/brain.py`
- Embeddings: `gemini-embedding-2-preview` — `src/rag.py`

---

## Step 6 — Environment variables

**Do not commit real secrets.** Defaults in `configs/config.py` are placeholders; override everything in production.

Create a `.env` file in the project root (optional but recommended). The project uses `python-dotenv` via `configs/api_keys.py` (so tokens work when you run `python app.py`).

| Variable | Required | Description |
|----------|----------|-------------|
| `FREELANCER_TOKEN` | Yes | Freelancer OAuth token for the API |
| `GEMINI_KEY` | Yes | Google Gemini / Google AI API key |
| `GOOGLE_API_KEY` | No (alias) | Optional override. If set, it takes precedence over `GEMINI_KEY`. |
| `TELEGRAM_TOKEN` | Yes for Telegram | Bot token from [@BotFather](https://t.me/BotFather) |
| `TELEGRAM_CHAT_ID` | Yes for notifications | Numeric chat ID (user or group) for `sendMessage` |
| `TELEGRAM_PROXY` | No | Route Telegram traffic via proxy/VPN (e.g. `http://host:port` or `https://host:port`). |
| `HEARTBEAT_PATH` | No | Path to heartbeat file (default `database/heartbeat.txt`) |
| `HEARTBEAT_STALE_SEC` | No | Seconds after which `/status` reports stale (default `120`) |

**Telegram chat ID**

- Message your bot, then open `https://api.telegram.org/bot<TELEGRAM_TOKEN>/getUpdates` and read `message.chat.id`, or use a bot like `@userinfobot`.
- For a **group**, add the bot to the group and read `chat.id` from `getUpdates` (often negative for groups).
- Set `TELEGRAM_CHAT_ID` to **only** the ID (digits, optional leading `-` for groups). Do not append URL query strings.

**Example `.env`:**

```env
FREELANCER_TOKEN=your_freelancer_oauth_token
GEMINI_KEY=your_google_ai_api_key
TELEGRAM_TOKEN=123456:ABC-DEF...
TELEGRAM_CHAT_ID=-1001234567890
# Optional: route Telegram traffic through a proxy/VPN
# TELEGRAM_PROXY=http://127.0.0.1:8080
```

If you do not use a `.env` file, export the same names in your shell before running.

---

## Step 7 — Configure search and safety (`configs/config.py`)

Edit these **before** running if defaults do not match your needs:

| Setting | Meaning |
|---------|---------|
| `SEARCH_QUERY` | Freelancer search query string |
| `MIN_PRICE` | Minimum average price (USD) in search filter |
| `LIMIT` | Max projects returned per search (overridable at runtime via Telegram) |
| `PROJECT_AGE` | Only consider jobs submitted within this many **hours** |
| `MAX_BID_ON_PROJECT` | Skip jobs that already have more than this many bids |
| `ALLOWED_CURR` / `ALLOWED_CONT` | Currency and allowed client country filters |
| `MIN_SCORE` | Minimum AI score (0–100) to consider bidding |
| `AUTO_BID` | `False` recommended: if `True`, the agent **places real bids** automatically |
| `SEARCH_INTERVAL` | Printed at startup; **note:** the periodic scheduler loop in `app.py` is **commented out** (see below) |

Runtime overrides (without editing files) are stored in `configs/runtime_overrides.json` when you use Telegram commands (see below).

---

## Step 8 — First run

From the **repository root**, with the virtual environment activated:

```bash
python app.py
```

Expected behavior:

1. SQLite DB is initialized under `database/`.
2. Heartbeat daemon and Telegram polling thread start.
3. One **batch** runs: fetch → filter → score → Telegram for qualifying projects.

**Important:** In the current `app.py`, the `while True` scheduler is **commented out**. The process runs **`run()` once** and then exits (except threads may keep the process alive briefly depending on your environment). To run repeatedly (e.g. every 15 minutes), either:

- Uncomment and fix the scheduler loop in `app.py`, or  
- Use **cron**, **systemd timers**, or another job runner to invoke `python app.py` on a schedule.

---

## Telegram bot commands

Commands are handled in `src/telegram_bot.py`. If `TELEGRAM_CHAT_ID` is set, only that chat can use commands (see `_allowed_chat`).

| Command | Action |
|---------|--------|
| `/help` or `/start` | Help text |
| `/config` | Show effective `LIMIT`, `MAX_BID_ON_PROJECT`, `PROJECT_AGE`, `AUTO_BID`, `MIN_SCORE` |
| `/set KEY VALUE` | Set a runtime override, e.g. `/set LIMIT 25` |
| `/setlimit N` | Shortcut for `LIMIT` |
| `/setmaxbid N` | `MAX_BID_ON_PROJECT` |
| `/setprojectage HOURS` | `PROJECT_AGE` |
| `/setminscore N` | `MIN_SCORE` (0–100) |
| `/setautobid true\|false` | `AUTO_BID` |
| `/status` | Heartbeat: process alive or stale |

---

## Project layout (reference)

```
AutoBidAgent/
├── app.py                 # Entry: init DB, threads, single run()
├── configs/
│   ├── config.py          # Defaults + env reads
│   └── runtime_overrides.json   # Created when you /set via Telegram
├── assets/
│   └── context.txt               # RAG source text
├── database/
│   ├── freelancer_projects.db   # SQLite (created on first run)
│   └── heartbeat.txt            # Last alive timestamp
├── src/
│   ├── brain.py           # Gemini: score + proposal
│   ├── rag.py             # FAISS + embeddings (loads at import)
│   ├── freelancer.py      # Freelancer API wrapper
│   ├── database.py        # SQLite helpers
│   ├── telegram.py        # Outbound notifications
│   ├── telegram_bot.py    # Long-polling command bot
│   ├── settings.py        # Runtime overrides
│   └── heartbeat.py
└── requirements.txt
```

---

## Troubleshooting

| Issue | What to check |
|-------|----------------|
| `ImportError` for `langchain_*` | `pip install -r requirements.txt` and add `langchain-core` / `langchain-text-splitters` if needed |
| Telegram send fails | `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID` correct; bot not blocked; group bot privacy settings if in a group |
| No projects | Relax `MIN_PRICE`, `PROJECT_AGE`, country filters, or `SEARCH_QUERY`; check Freelancer API quotas |
| Gemini errors | API key billing/quotas; model names still valid in your region |
| RAG fails on startup | Ensure `assets/context.txt` exists and is readable |
| First run is slow | FAISS index is built at import time in `src/rag.py` (normal) |

---

## Security checklist
- Rotate any keys that were ever committed or shared.
- Keep secrets out of the repo (use `.env` and never hard-code tokens).
- Keep `AUTO_BID` off until you trust scoring and proposals.
- Restrict who can talk to your Telegram bot (`TELEGRAM_CHAT_ID`).

---

## License / disclaimer

Use this software at your own risk. Automated bidding may violate platform terms or local laws if misused. Verify Freelancer.com’s current API and terms of service before production use.
