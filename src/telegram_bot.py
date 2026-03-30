"""
Long-polling Telegram bot: config overrides, /status from heartbeat.
Run in a daemon thread from app.py.
"""
import threading
import time
import requests

from configs.config import TELEGRAM_TOKEN, CHAT_ID
from src import heartbeat
from src.settings import all_effective, coerce_and_validate, parse_bool, set_value


def _allowed_chat(chat_id: str) -> bool:
    if not CHAT_ID or not str(CHAT_ID).strip():
        return True
    return str(chat_id) == str(CHAT_ID).strip()


def _help_text() -> str:
    return (
        "<b>Commands</b>\n"
        "/config — show LIMIT, MAX_BID_ON_PROJECT, PROJECT_AGE, AUTO_BID, MIN_SCORE\n"
        "/set KEY VALUE — e.g. <code>/set LIMIT 25</code>\n"
        "/setlimit N  /setmaxbid N  /setprojectage HOURS  /setminscore N\n"
        "/setautobid true|false\n"
        "/status — process running or stale heartbeat\n"
        "/help — this text"
    )


def _handle_message(text: str, chat_id: str) -> str:
    if not _allowed_chat(chat_id):
        return "Unauthorized for this chat."

    lines = (text or "").strip().split(maxsplit=1)
    cmd = lines[0].split("@")[0].lower() if lines else ""
    rest = lines[1].strip() if len(lines) > 1 else ""

    if cmd in ("/start", "/help"):
        return _help_text()

    if cmd == "/status":
        return heartbeat.status_text()

    if cmd == "/config":
        d = all_effective()
        parts = [f"<b>{k}</b>: <code>{d[k]}</code>" for k in sorted(d)]
        return "\n".join(parts)

    if cmd == "/set":
        parts = rest.split(maxsplit=1)
        if len(parts) < 2:
            return "Usage: /set KEY VALUE (e.g. /set LIMIT 20)"
        key, val = parts[0].strip().upper(), parts[1].strip()
        aliases = {
            "LIMIT": "LIMIT",
            "MAX_BID_ON_PROJECT": "MAX_BID_ON_PROJECT",
            "MAXBID": "MAX_BID_ON_PROJECT",
            "PROJECT_AGE": "PROJECT_AGE",
            "PROJECTAGE": "PROJECT_AGE",
            "AGE": "PROJECT_AGE",
            "AUTO_BID": "AUTO_BID",
            "AUTOBID": "AUTO_BID",
            "MIN_SCORE": "MIN_SCORE",
            "MINSCORE": "MIN_SCORE",
        }
        key = aliases.get(key, key)
        try:
            coerced = coerce_and_validate(key, val)
            set_value(key, coerced)
        except Exception as e:
            return f"Error: {e}"
        return f"OK — <b>{key}</b> = <code>{all_effective()[key]}</code>"

    if cmd == "/setlimit":
        try:
            set_value("LIMIT", int(rest))
        except Exception as e:
            return f"Error: {e}"
        return f"OK — LIMIT = <code>{all_effective()['LIMIT']}</code>"

    if cmd == "/setmaxbid":
        try:
            set_value("MAX_BID_ON_PROJECT", int(rest))
        except Exception as e:
            return f"Error: {e}"
        return f"OK — MAX_BID_ON_PROJECT = <code>{all_effective()['MAX_BID_ON_PROJECT']}</code>"

    if cmd == "/setprojectage":
        try:
            set_value("PROJECT_AGE", int(rest))
        except Exception as e:
            return f"Error: {e}"
        return f"OK — PROJECT_AGE = <code>{all_effective()['PROJECT_AGE']}</code>"

    if cmd == "/setminscore":
        try:
            set_value("MIN_SCORE", int(rest))
        except Exception as e:
            return f"Error: {e}"
        return f"OK — MIN_SCORE = <code>{all_effective()['MIN_SCORE']}</code>"

    if cmd == "/setautobid":
        try:
            set_value("AUTO_BID", parse_bool(rest))
        except Exception as e:
            return f"Error: {e}"
        return f"OK — AUTO_BID = <code>{all_effective()['AUTO_BID']}</code>"

    return "Unknown command. Try /help"


def _poll_loop():
    if not TELEGRAM_TOKEN or TELEGRAM_TOKEN == "bot-token":
        print("Telegram bot: set TELEGRAM_TOKEN to enable command polling.")
        return

    offset = 0
    base = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"
    while True:
        try:
            r = requests.get(
                f"{base}/getUpdates",
                params={"offset": offset, "timeout": 45},
                timeout=55,
            )
            if not r.ok:
                time.sleep(5)
                continue
            data = r.json()
            for u in data.get("result", []):
                offset = u["update_id"] + 1
                msg = u.get("message") or u.get("edited_message")
                if not msg:
                    continue
                chat = msg.get("chat") or {}
                cid = str(chat.get("id", ""))
                text = msg.get("text") or ""
                if not text.startswith("/"):
                    continue
                reply = _handle_message(text, cid)
                try:
                    requests.post(
                        f"{base}/sendMessage",
                        json={
                            "chat_id": cid,
                            "text": reply,
                            "parse_mode": "HTML",
                        },
                        timeout=30,
                    )
                except requests.RequestException:
                    pass
        except requests.RequestException:
            time.sleep(5)
        except Exception as e:
            print(f"Telegram bot loop error: {e}")
            time.sleep(5)


def start_telegram_bot_thread():
    t = threading.Thread(target=_poll_loop, daemon=True, name="telegram_bot")
    t.start()
    return t
