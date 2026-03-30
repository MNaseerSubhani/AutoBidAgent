import html
import requests

from configs.config import TELEGRAM_TOKEN, CHAT_ID


def send_telegram(text: str, parse_mode: str = "HTML") -> bool:
    """Send a message to CHAT_ID. Returns True on HTTP 200."""
    if not TELEGRAM_TOKEN or TELEGRAM_TOKEN == "bot-token":
        print("Telegram: set TELEGRAM_TOKEN in configs/config.py or env.")
        return False
    if not CHAT_ID:
        print("Telegram: set CHAT_ID / TELEGRAM_CHAT_ID for notifications.")
        return False
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    r = requests.post(
        url,
        json={
            "chat_id": CHAT_ID,
            "text": text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": False,
        },
        timeout=30,
    )
    if not r.ok:
        print(f"Telegram send failed: {r.status_code} {r.text[:200]}")
    return r.ok


def send_telegram_to_chat(chat_id: str, text: str, parse_mode: str = "HTML") -> bool:
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    r = requests.post(
        url,
        json={
            "chat_id": chat_id,
            "text": text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": False,
        },
        timeout=30,
    )
    return r.ok


def format_bid_ready_message(
    project: dict,
    score: int,
    amount: float,
    proposal: str,
    auto_bid: bool,
) -> str:
    """HTML message for manual review / bid: title, link, budget, score, proposal."""
    title = html.escape(project.get("title") or "")
    url = project.get("url") or ""
    pid = project.get("project_id", "")
    curr = html.escape(str(project.get("currency") or ""))
    bmin = project.get("budget_minimum")
    bmax = project.get("budget_maximum")
    budget_line = f"{curr} {bmin} – {bmax}" if bmin is not None and bmax is not None else html.escape(str(project.get("budget_amount", "")))

    safe_url = html.escape(url, quote=True)
    link_html = f'<a href="{safe_url}">Open on Freelancer</a>'
    prop = html.escape((proposal or "")[:3500])
    mode = "AUTO_BID will place bid" if auto_bid else "AUTO_BID is off — paste proposal manually"

    return (
        "<b>Bid decision — ready</b>\n"
        f"<b>Project</b> #{html.escape(str(pid))}\n"
        f"<b>Title</b> {title}\n"
        f"{link_html}\n\n"
        f"<b>Score</b> {score}\n"
        f"<b>Suggested amount</b> {amount}\n"
        f"<b>Budget</b> {budget_line}\n"
        f"<b>Mode</b> {html.escape(mode)}\n\n"
        "<b>Proposal draft</b>\n"
        f"<pre>{prop}</pre>"
    )
