import functools
import http.server
import json
import os
import socketserver
import threading
import time
from datetime import datetime, timedelta, timezone
import schedule

from configs.config import *
from configs.runtime_settings import default_settings, load_settings, save_settings
from src.freelancer import FreeLancer
from src.database import *
from src.rag import *
from src.brain import *
from src.dashboard import render_dashboard_files

freelancer = FreeLancer(FREELANCER_TOKEN)


def _start_dashboard_http_server() -> None:
    """Serve dashboard HTML over HTTP (bind 0.0.0.0) so Docker port mapping works."""
    if DASHBOARD_PORT <= 0:
        return
    root = os.path.dirname(os.path.abspath(DASHBOARD_HTML_PATH)) or "."

    class _Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=root, **kwargs)

        def _send_json(self, status: int, payload: dict) -> None:
            body = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path.rstrip("/") == "/api/settings":
                self._send_json(200, load_settings())
                return
            return super().do_GET()

        def do_POST(self):
            if self.path.rstrip("/") != "/api/settings":
                self.send_error(404)
                return

            try:
                length = int(self.headers.get("Content-Length") or "0")
            except Exception:
                length = 0
            raw = self.rfile.read(max(0, length)) if length else b""
            try:
                data = json.loads(raw.decode("utf-8") or "{}")
            except Exception:
                data = {}
            if not isinstance(data, dict):
                data = {}

            # Allow "auto_bid" to arrive as string from <select>
            if "auto_bid" in data and isinstance(data["auto_bid"], str):
                data["auto_bid"] = data["auto_bid"].strip().lower() in {"1", "true", "yes", "y", "on"}

            effective = save_settings(data)
            self._send_json(200, effective)

        def log_message(self, format, *args):
            # Keep dashboard server quiet in the agent loop output.
            return

    class _ReusableThreadingTCPServer(socketserver.ThreadingTCPServer):
        allow_reuse_address = True

    try:
        httpd = _ReusableThreadingTCPServer(("0.0.0.0", DASHBOARD_PORT), _Handler)
    except OSError as e:
        print(f"Dashboard HTTP server could not bind 0.0.0.0:{DASHBOARD_PORT}: {e}")
        return
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    name = os.path.basename(DASHBOARD_HTML_PATH)
    print(f"Dashboard in browser: http://localhost:{DASHBOARD_PORT}/{name}")


def _utc_iso_after(seconds_from_now: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds_from_now)).isoformat(timespec="seconds")


def _place_bid_and_record(project: dict, amount: int, proposal: str, decision: str, score: int) -> None:
    project_id = int(project["project_id"])

    record_bid_event(
        project_id=project_id,
        event_type="attempt",
        amount=float(amount),
        decision=decision,
        score=score,
        error=None,
    )
    set_bid_attempted(project_id)

    resp = freelancer.place_bid(project, amount, proposal)
    success = False
    error = None

    if isinstance(resp, dict):
        success = bool(resp.get("success"))
        error = resp.get("error")
    else:
        # Backwards compatibility in case SDK return format changes
        success = resp is not None
        error = None

    if success:
        record_bid_event(
            project_id=project_id,
            event_type="success",
            amount=float(amount),
            decision=decision,
            score=score,
            error=None,
        )
        set_bid_success(project_id)
        try:
            with open(BIDS_LOG_PATH, "a", encoding="utf-8") as f:
                f.write(f"[{datetime.now(timezone.utc).isoformat(timespec='seconds')}] project={project_id} attempt=success amount={amount}\n")
        except Exception:
            pass
    else:
        record_bid_event(
            project_id=project_id,
            event_type="failure",
            amount=float(amount),
            decision=decision,
            score=score,
            error=error or "Bid failed (unknown error)",
        )
        queue_retry(project_id, error or "Bid failed (unknown error)", next_retry_at=_utc_iso_after(RETRY_DELAY_SEC))
        try:
            with open(BIDS_LOG_PATH, "a", encoding="utf-8") as f:
                err = error or "Bid failed (unknown error)"
                f.write(f"[{datetime.now(timezone.utc).isoformat(timespec='seconds')}] project={project_id} attempt=failure amount={amount} error={err}\n")
        except Exception:
            pass


def run():
   
    print(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Agent cycle started...")
    settings = load_settings()
    auto_bid = bool(settings.get("auto_bid", default_settings()["auto_bid"]))
    min_score = int(settings.get("min_score", default_settings()["min_score"]))
    search_url = str(settings.get("search_url", default_settings()["search_url"]))
    try:
        projects = freelancer.get_project(search_url=search_url) or []
    except Exception as e:
        print("Project fetch failed:", e)
        projects = []

    # 1) Ingest + analyze newly discovered projects
    for p in projects:
        project_id = p.get("project_id")
        if not project_id:
            continue
        if project_exists(project_id):
            continue

        save_project(p)

        try:
            detail = freelancer.get_project_by_id(project_id)
        except Exception as e:
            print("Project details fetch failed:", e)
            detail = None
        
        

        if detail:
            desc = detail.get("description") or ""
            
            update_description(project_id, desc)
            p["description"] = desc
        

        try:
            context = retrieve_context(p.get("description") or "")
            decision, score = analysze_project(p, context)
            set_project_analysis(int(project_id), decision=decision, score=int(score))
        except Exception as e:
            print("Analysis failed (will retry later):", e)
            continue

  
        if not auto_bid:
            continue
        if decision != "YES" or score < min_score:
            continue

        try:
            amount = freelancer.generate_bid_amount(p)
            proposal = generate_proposal(p, context)

            _place_bid_and_record(p, amount, proposal, decision=decision, score=int(score))
        except Exception as e:
            queue_retry(int(project_id), repr(e), next_retry_at=_utc_iso_after(RETRY_DELAY_SEC))

    # 2) Retry failed bids (offline-first; resumes when network is back)
    try:
        retry_projects = get_retry_projects(limit=RETRY_BATCH_SIZE, max_retries=MAX_RETRIES)
    except Exception as e:
        print("Retry queue read failed:", e)
        retry_projects = []

    for rp in retry_projects:
        project = rp["project"]
        decision = rp["decision"] or "NO"
        score = int(rp.get("score") or 0)
        if decision != "YES" or score < min_score:
            continue

        try:
            context = retrieve_context(rp.get("description") or project.get("description") or "")
            amount = freelancer.generate_bid_amount(project)
            proposal = generate_proposal(project, context)
            _place_bid_and_record(project, amount, proposal, decision=decision, score=score)
        except Exception as e:
            queue_retry(int(rp.get("project_id")), repr(e), next_retry_at=_utc_iso_after(RETRY_DELAY_SEC))

    # 2.5) Analyze pending projects (processed=0) so analysis/proposal failures recover too
    try:
        unprocessed = get_unprocessed_projects(limit=RETRY_BATCH_SIZE)
    except Exception as e:
        print("Unprocessed read failed:", e)
        unprocessed = []

    for up in unprocessed:
        project_id = up.get("id")
        if not project_id:
            continue

        proj = up.get("data") or {}
        proj["project_id"] = int(project_id)
        proj["title"] = up.get("title") or proj.get("title") or ""
        proj["description"] = up.get("description") or proj.get("description") or ""

        try:
            context = retrieve_context(proj.get("description") or "")
            decision, score = analysze_project(proj, context)
            set_project_analysis(int(project_id), decision=decision, score=int(score))
        except Exception as e:
            print("Pending analysis failed (will retry later):", e)
            continue

        if not auto_bid:
            continue
        if decision != "YES" or int(score) < min_score:
            continue

        try:
            amount = freelancer.generate_bid_amount(proj)
            proposal = generate_proposal(proj, context)
            _place_bid_and_record(proj, amount, proposal, decision=decision, score=int(score))
        except Exception as e:
            queue_retry(int(project_id), repr(e), next_retry_at=_utc_iso_after(RETRY_DELAY_SEC))
        
    # 3) Update dashboard files from DB
    try:
        render_dashboard_files()
    except Exception as e:
        print("Dashboard render failed:", e)

     

# ====================== Scheduler ======================
def start_scheduler(interval_minutes=30):
    init_db()
    _start_dashboard_http_server()

    schedule.every(interval_minutes).minutes.do(run)
  
    settings = load_settings()
    auto_bid = bool(settings.get("auto_bid", default_settings()["auto_bid"]))
    min_score = int(settings.get("min_score", default_settings()["min_score"]))
    search_url = str(settings.get("search_url", default_settings()["search_url"]))
    print(f"Freelancer Auto-Bidder Dashboard Mode Started")
    print(f"   Checking database every {interval_minutes} minutes")
    print(f"   Search URL: {search_url!r}")
    bid_multiplier = float(settings.get("bid_multiplier", default_settings()["bid_multiplier"]))
    print(f"   Auto Bid: {auto_bid} | Min Score: {min_score} | Bid Multiplier: {bid_multiplier}")
    print(f"   Results available in: {DASHBOARD_HTML_PATH} + {DASHBOARD_TXT_PATH}")
    print("-" * 85)

    run()

    while True:
        schedule.run_pending()
        time.sleep(30)


if __name__ == "__main__":
    try:
        start_scheduler(interval_minutes=SEARCH_INTERVAL)
    except KeyboardInterrupt:
        print("\nScheduler stopped.")
