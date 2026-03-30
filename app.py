import time
from datetime import datetime

from configs.config import *
from src.freelancer import FreeLancer
from src.database import *
from src.rag import *
from src.brain import *
from src.telegram import send_telegram, format_bid_ready_message
from src.telegram_bot import start_telegram_bot_thread
from src.heartbeat import touch, start_daemon_thread
from src.settings import get as setting

freelancer = FreeLancer(FREELANCER_TOKEN)


def run():
    touch()
    print(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Fetching projects...")
    projects = freelancer.get_project()
    if not projects:
        print("No projects fetched this time.")
        return

    min_score = setting("MIN_SCORE")
    auto_bid = setting("AUTO_BID")

    for p in projects:
        project_id = p.get("project_id")
        if not project_id:
            continue

        if project_exists(project_id):
            continue

        save_project(p)
        detail = freelancer.get_project_by_id(project_id)
        if not detail:
            continue
        desc = detail.get("description") or ""
        update_description(project_id, desc)
        p["description"] = desc

        context = retrieve_context(p["description"])

        decision, score = analysze_project(p, context)

        print(score, p["title"])

        if not decision or score < min_score:
            continue

        amount = freelancer.generate_bid_amount(p)
        proposal = generate_proposal(p, context)
        print(p["url"])

        msg = format_bid_ready_message(
            p, score=score, amount=amount, proposal=proposal, auto_bid=auto_bid
        )
        send_telegram(msg)

        if auto_bid:
            freelancer.place_bid(p, amount, proposal)

        touch()


# ====================== Scheduler ======================
def start_scheduler(interval_minutes=30):
    init_db()

    touch()
    start_daemon_thread(interval_sec=30.0)
    start_telegram_bot_thread()

    print("SSSSSSSSSSSSSSS")

    
    print(f"Scheduler started → Running every {interval_minutes} minutes")
    print(f"   Database: {DB_PATH}")
    print("   Telegram: /config, /status, /help (bot polling)")
    print("-" * 80)
    # schedule.every(15).minutes.do(run)
    run()

    # while True:
    #     schedule.run_pending()
    #     time.sleep(30)


if __name__ == "__main__":
    try:
        start_scheduler(interval_minutes=SEARCH_INTERVAL)
    except KeyboardInterrupt:
        print("\nScheduler stopped.")
