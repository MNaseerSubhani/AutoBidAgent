# AutoBidAgent

Python agent that searches [Freelancer.com](https://www.freelancer.com) for fixed-price projects matching your filters, against your portfolio text (RAG), drafts a proposal, and can place bids automatically. It also writes a local HTML/TXT dashboard.

---

## 1 Quickstart (run locally on any OS with Docker)

### Step 1 — Freelancer API token

1. Log in to [Freelancer.com](https://www.freelancer.com) and open the [developer / API](https://www.freelancer.com/api) area (create a developer app if required).

---
### Step 2 — Google Gemini API key

1. Open [Google AI Studio](https://aistudio.google.com/) (or your Google Cloud / Gemini setup).
2. Create an API key with access to the models your code expects.


**Model names in this repo** (if Google deprecates or renames them, update in code):

- Chat: `gemini-3.1-flash-lite-preview` — `src/brain.py`
- Embeddings: `gemini-embedding-2-preview` — `src/rag.py`

---

### Step 3 — Environment variables

- Create a `.env` file and add `FREELANCER_TOKEN` and `GOOGLE_API_KEY`. As:

```
FREELANCER_TOKEN = freelancerToken 
GOOGLE_API_KEY = googapitoken
```

### Step 4 — Create docker-compose.yml 
```
version: '3'
services:
  autobidder:
    image: naseer3969/autobidagent:v0
    restart: always
    env_file:
      - .env
    ports:
      - "8080:8080"
    environment:
      - DASHBOARD_PORT=8080
```

```bash
docker compose pull                   # for pullng the image
docker compose up -d                 # run image 
docker compose ps                    # running services
docker compose logs -f autobidder    # follow container logs
docker compose exec autobidder bash  # shell inside the container
docker compose down                  # for closing the docker
```

**Chrome (required for project search):** The agent controls a logged-in Chrome on your PC — not inside the container. Before `docker compose up`:
on Window
```powershell
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="C:\chrome-debug"   
```  

Log in to Freelancer in that Chrome window. The container reaches it at `http://host.docker.internal:9222` (configured in `docker-compose.yml`). Verify on the host: http://localhost:9222/json/version should return JSON.

After the container starts, open the dashboard in your browser: **http://localhost:8080/dashboard.html** (same port as `DASHBOARD_PORT` / `ports` in compose). Set `DASHBOARD_PORT=0` to disable the built-in HTTP server.


## 2 Make Changes in the code

### Step 1 — Init the repo
```
git clone https://github.com/Olektra-AI/AutoBidAgent.git
```
### Step 2 — Create enviorment
```
conda env create --name autobid
conda activate autobid

```

### Step 3 — Install requirements.txt

```
pip install -r requirements.txt
```

### Step 4 — Run app

```
python app.py
```

### Step 5 — Build in docker, run and push

```
docker build -t naseer3969/autobidagent:v0 .   #build image
docker run naseer3969/autobidagent:v0          # run docker image
docker push naseer3969/autobidagent:v0         # push to docker hub

```

























# What it does (flow)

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


##  Configure search and safety (`configs/config.py`)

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



Expected behavior:

1. SQLite DB is initialized under `database/`.
2. The agent runs immediately once, then continues every `SEARCH_INTERVAL` minutes (see `app.py` → `start_scheduler()`).
3. A local dashboard is rendered to `dashboard.html` + `dashboard.txt`.

---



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
│   └── api_keys.py        # Reads secrets from env
├── assets/
│   └── context.txt               # RAG source text
├── database/
│   ├── freelancer_projects.db   # SQLite (created on first run)
├── src/
│   ├── brain.py           # Gemini: score + proposal
│   ├── rag.py             # FAISS + embeddings (loads at import)
│   ├── freelancer.py      # Freelancer API wrapper
│   ├── database.py        # SQLite helpers
│   └── dashboard.py       # Renders dashboard.html/txt from DB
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
