import time
import threading
from typing import Optional

from pathlib import Path

from configs.config import HEARTBEAT_PATH, HEARTBEAT_STALE_SEC


def touch():
    """Mark process alive (call from main loop or heartbeat thread)."""
    try:
        path = Path(HEARTBEAT_PATH)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(str(time.time()))
    except OSError:
        pass


def read_last_beat() -> Optional[float]:
    try:
        with open(HEARTBEAT_PATH, encoding="utf-8") as f:
            return float(f.read().strip())
    except (OSError, ValueError):
        return None


def status_text() -> str:
    last = read_last_beat()
    if last is None:
        return "No heartbeat file yet — process may not have started or path is wrong."
    age = time.time() - last
    if age <= HEARTBEAT_STALE_SEC:
        return f"Running (last heartbeat {age:.0f}s ago)."
    return f"Likely stopped or crashed — last heartbeat {age:.0f}s ago (stale after {HEARTBEAT_STALE_SEC}s)."


def start_daemon_thread(interval_sec: float = 30.0):
    """Background heartbeat so /status works even when the job loop is idle."""

    def loop():
        while True:
            touch()
            time.sleep(interval_sec)

    t = threading.Thread(target=loop, daemon=True, name="heartbeat")
    t.start()
    return t
