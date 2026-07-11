"""Start Chrome with CDP when the agent needs a logged-in browser session."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from urllib.parse import urlparse, urlunparse

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_DEFAULT_PROFILE = _PROJECT_ROOT / ".chrome-debug-profile"


def _cdp_host(cdp_url: str) -> str:
    return (urlparse(cdp_url).hostname or "").lower()


def _cdp_request_headers(cdp_url: str) -> Dict[str, str]:
    # Chrome CDP only accepts Host: localhost, 127.0.0.1, or an IP — not host.docker.internal.
    if _cdp_host(cdp_url) == "host.docker.internal":
        return {"Host": "localhost"}
    return {}


# def connect_chrome_over_cdp(playwright: Any, cdp_url: str, *, timeout_ms: float = 30000) -> Any:
#     """
#     Connect Playwright to Chrome via CDP.

#     Docker: Chrome accepts HTTP only with Host: localhost. Use connect_over_cdp
#     (not connect) with is_local=False so Playwright rewrites ws://localhost to the
#     host.docker.internal endpoint including port 9222.
#     """
#     kwargs: Dict[str, Any] = {"timeout": timeout_ms}
#     if _cdp_host(cdp_url) == "host.docker.internal":
#         kwargs["headers"] = {"Host": "localhost"}
#         kwargs["is_local"] = False
#     return playwright.chromium.connect_over_cdp(cdp_url, **kwargs)

def connect_chrome_over_cdp(playwright: Any, cdp_url: str, *, timeout_ms: float = 30000) -> Any:
    import json

    version_url = f"{cdp_url.rstrip('/')}/json/version"

    req = Request(
        version_url,
        headers={"Host": "localhost"}
    )

    with urlopen(req, timeout=5) as resp:
        data = json.loads(resp.read().decode())

    ws_url = data["webSocketDebuggerUrl"]

    print("CDP ORIGINAL:", ws_url)

    

    parsed = urlparse(ws_url)

    ws_url = urlunparse((
        parsed.scheme,
        "host.docker.internal:9222",
        parsed.path,
        parsed.params,
        parsed.query,
        parsed.fragment,
    ))

    print("FINAL WS URL SENT TO PLAYWRIGHT:")
    print(ws_url)
    print("===============================")

    return playwright.chromium.connect_over_cdp(
        ws_url,
        timeout=timeout_ms,
        headers={
            "Host": "localhost"
        }
    )

def _cdp_ready(cdp_url: str, timeout: float = 2.0) -> bool:
    version_url = f"{cdp_url.rstrip('/')}/json/version"
    try:
        req = Request(version_url, headers=_cdp_request_headers(cdp_url))
        with urlopen(req, timeout=timeout) as resp:
            return resp.status == 200
    except (URLError, OSError, ValueError):
        return False


def _is_local_cdp(cdp_url: str) -> bool:
    host = (urlparse(cdp_url).hostname or "").lower()
    return host in ("localhost", "127.0.0.1", "::1")


def _cdp_port(cdp_url: str) -> int:
    parsed = urlparse(cdp_url)
    if parsed.port:
        return parsed.port
    return 443 if parsed.scheme == "https" else 80


def _find_chrome_executable() -> Optional[str]:
    explicit = os.environ.get("CHROME_PATH", "").strip()
    if explicit and os.path.isfile(explicit):
        return explicit

    if sys.platform == "win32":
        candidates = [
            os.path.join(os.environ.get("ProgramFiles", ""), "Google", "Chrome", "Application", "chrome.exe"),
            os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Google", "Chrome", "Application", "chrome.exe"),
        ]
    elif sys.platform == "darwin":
        candidates = [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        ]
    else:
        candidates = [
            "/usr/bin/google-chrome",
            "/usr/bin/google-chrome-stable",
            "/usr/bin/chromium",
            "/usr/bin/chromium-browser",
        ]

    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


def ensure_chrome_cdp(
    cdp_url: str,
    *,
    profile_dir: Optional[Path] = None,
    timeout_sec: int = 30,
) -> None:
    """
    Connect to Chrome at cdp_url, launching debug Chrome locally if needed.

    Uses a separate profile (.chrome-debug-profile) so your normal Chrome can stay open.
    Log in to Freelancer once in that window; the session is reused on later runs.
    """
    if _cdp_ready(cdp_url):
        return

    if not _is_local_cdp(cdp_url):
        raise RuntimeError(
            f"Chrome CDP is not reachable at {cdp_url}. "
            "Start debug Chrome on the host machine."
        )

    chrome_path = _find_chrome_executable()
    if not chrome_path:
        raise RuntimeError(
            "Chrome CDP is not running and Chrome was not found on this machine.\n"
            "Install Google Chrome or set CHROME_PATH to chrome.exe."
        )

    profile = profile_dir or _DEFAULT_PROFILE
    profile.mkdir(parents=True, exist_ok=True)
    port = _cdp_port(cdp_url)

    args = [
        chrome_path,
        f"--remote-debugging-port={port}",
        "--remote-debugging-address=0.0.0.0",
        f"--user-data-dir={profile}",
    ]

    print(f"Starting debug Chrome (profile: {profile})...")
    popen_kwargs: dict = {
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if sys.platform == "win32":
        popen_kwargs["creationflags"] = (
            subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        )
    else:
        popen_kwargs["start_new_session"] = True

    subprocess.Popen(args, **popen_kwargs)

    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        if _cdp_ready(cdp_url):
            print("Debug Chrome is ready.")
            return
        time.sleep(0.5)

    raise RuntimeError(
        f"Started Chrome but CDP did not respond at {cdp_url} within {timeout_sec}s.\n"
        "Close other Chrome windows using the same profile, then try again."
    )
