# AutoBidAgent

Python agent that searches [Freelancer.com](https://www.freelancer.com) for fixed-price projects matching your filters, scores each new project with **Google Gemini** against your portfolio text (RAG), optionally drafts a proposal, and can optionally place bids automatically. It also writes a local HTML/TXT dashboard.

---

## Quickstart (run locally)

```bash
git clone <your-repo-url>
cd AutoBidAgent

python3 -m venv .venv
source .venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt

# required: your RAG/portfolio text
mkdir -p assets
${EDITOR:-nano} assets/context.txt

# required: secrets (see Step 6)
${EDITOR:-nano} .env

python app.py
```

Open `dashboard.html` after the agent runs (it updates continuously).

---

## What it does (flow)

1. **Search** — Uses the Freelancer API with filters (currency, country, project age, bid count, etc.; see `configs/config.py`).
2. **Deduplicate** — Skips projects already stored in SQLite (`database/freelancer_projects.db`).
3. **Enrich** — Loads full project description via the API.
4. **RAG** — Embeds the job text and retrieves similar chunks from `assets/context.txt` (FAISS + Gemini embeddings).
5. **Decide** — Gemini returns YES/NO and a 0–100 score; if below `MIN_SCORE`, the project is skipped.
6. **Optional auto-bid** — If `AUTO_BID` is true, calls the Freelancer API to place a bid (use with care).
7. **Dashboard** — Renders `dashboard.html` + `dashboard.txt` from the SQLite DB so you can monitor runs locally.

---

## Prerequisites

| Requirement | Purpose |
|-------------|---------|
| **Python 3.10+** (3.11+ recommended) | Runtime |
| **Freelancer.com OAuth token** | API access (`freelancersdk`) |
| **Google AI (Gemini) API key** | Chat model + embeddings (`langchain-google-genai`) |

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
conda venv create --name autobid
conda activate autobid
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
| `GOOGLE_API_KEY` | Yes | Google Gemini / Google AI API key |

**Example `.env`:**

```env
FREELANCER_TOKEN=your_freelancer_oauth_token
GOOGLE_API_KEY=your_google_ai_api_key
```

If you do not use a `.env` file, export the same names in your shell before running.

---

## Step 7 — Configure search and safety (`configs/config.py`)

Edit these **before** running if defaults do not match your needs:

| Setting | Meaning |
|---------|---------|
| `SEARCH_QUERY` | Freelancer search query string |
| `MIN_PRICE` | Minimum average price (USD) in search filter |
| `LIMIT` | Max projects returned per search |
| `PROJECT_AGE` | Only consider jobs submitted within this many **hours** |
| `MAX_BID_ON_PROJECT` | Skip jobs that already have more than this many bids |
| `ALLOWED_CURR` / `ALLOWED_CONT` | Currency and allowed client country filters |
| `MIN_SCORE` | Minimum AI score (0–100) to consider bidding |
| `AUTO_BID` | `False` recommended: if `True`, the agent **places real bids** automatically |
| `SEARCH_INTERVAL` | Minutes between cycles when running continuously (default is used by `app.py`) |

---

## Step 8 — First run

From the **repository root**, with the virtual environment activated:

```bash
python app.py
```

Expected behavior:

1. SQLite DB is initialized under `database/`.
2. The agent runs immediately once, then continues every `SEARCH_INTERVAL` minutes (see `app.py` → `start_scheduler()`).
3. A local dashboard is rendered to `dashboard.html` + `dashboard.txt`.

---

## Run on boot (systemd, recommended)

This repo includes a unit file at `deploy/autobidagent.service`. Use it to start the agent automatically on every system boot.

### 1) Create a secrets file for systemd

Create `deploy/.env` (this file is loaded by the service via `EnvironmentFile=`):

```bash
cd /home/tic/Desktop/github/AutoBidAgent
${EDITOR:-nano} deploy/.env
```

Minimum keys to set in `deploy/.env`:

- `FREELANCER_TOKEN=...`
- `GOOGLE_API_KEY=...`

### 2) Install the service

```bash
sudo cp deploy/autobidagent.service /etc/systemd/system/autobidagent.service
sudo systemctl daemon-reload
```

If your repo path is different, edit the installed unit:

```bash
sudo systemctl edit --full autobidagent.service
```

### 3) Enable and start (starts now + on boot)

```bash
sudo systemctl enable --now autobidagent.service
```

### 4) Day-to-day commands (precise)

```bash
sudo systemctl status autobidagent.service
sudo systemctl restart autobidagent.service
sudo systemctl stop autobidagent.service

# live logs
journalctl -u autobidagent.service -f

# last 200 lines
journalctl -u autobidagent.service -n 200 --no-pager
```

### 5) Dashboard location

By default the service writes:

- `dashboard.html`
- `dashboard.txt`
- `bids_log.txt`

in the repo `WorkingDirectory` (see `configs/config.py` for `DASHBOARD_*` / `BIDS_LOG_PATH`).

---

## Project layout (reference)

```
AutoBidAgent/
├── app.py                 # Entry: init DB, continuous scheduler loop
├── configs/
│   ├── config.py          # Defaults + env reads
│   └── api_keys.py         # Reads secrets from env
├── assets/
│   └── context.txt               # RAG source text
├── database/
│   ├── freelancer_projects.db   # SQLite (created on first run)
├── src/
│   ├── brain.py           # Gemini: score + proposal
│   ├── rag.py             # FAISS + embeddings (loads at import)
│   ├── freelancer.py      # Freelancer API wrapper
│   ├── database.py        # SQLite helpers
│   └── dashboard.py        # Renders dashboard.html/txt from DB
└── requirements.txt
```

---

## Troubleshooting

| Issue | What to check |
|-------|----------------|
| `ImportError` for `langchain_*` | `pip install -r requirements.txt` and add `langchain-core` / `langchain-text-splitters` if needed |
| No projects | Relax `MIN_PRICE`, `PROJECT_AGE`, country filters, or `SEARCH_QUERY`; check Freelancer API quotas |
| Gemini errors | API key billing/quotas; model names still valid in your region |
| RAG fails on startup | Ensure `assets/context.txt` exists and is readable |
| First run is slow | FAISS index is built at import time in `src/rag.py` (normal) |

---

## Security checklist
- Rotate any keys that were ever committed or shared.
- Keep secrets out of the repo (use `.env` and never hard-code tokens).
- Keep `AUTO_BID` off until you trust scoring and proposals.

---

## License / disclaimer

Use this software at your own risk. Automated bidding may violate platform terms or local laws if misused. Verify Freelancer.com’s current API and terms of service before production use.
