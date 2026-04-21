import json
import os
from typing import Any, Dict

from configs import config as default_config


RUNTIME_SETTINGS_PATH = os.environ.get(
    "RUNTIME_SETTINGS_PATH",
    os.path.join(os.path.dirname(__file__), "runtime_settings.json"),
)


def default_settings() -> Dict[str, Any]:
    return {
        "search_query": getattr(default_config, "SEARCH_QUERY", "python"),
        "min_score": int(getattr(default_config, "MIN_SCORE", 85)),
        "auto_bid": bool(getattr(default_config, "AUTO_BID", False)),
    }


def _coerce_and_validate(raw: Dict[str, Any]) -> Dict[str, Any]:
    out = default_settings()

    if "search_query" in raw:
        sq = raw.get("search_query")
        if isinstance(sq, str):
            out["search_query"] = sq.strip()

    if "min_score" in raw:
        ms = raw.get("min_score")
        try:
            ms_i = int(ms)
            out["min_score"] = max(0, min(100, ms_i))
        except Exception:
            pass

    if "auto_bid" in raw:
        ab = raw.get("auto_bid")
        if isinstance(ab, bool):
            out["auto_bid"] = ab
        elif isinstance(ab, str):
            out["auto_bid"] = ab.strip().lower() in {"1", "true", "yes", "y", "on"}
        elif isinstance(ab, (int, float)):
            out["auto_bid"] = bool(ab)

    # Never allow empty query (Freelancer API can behave oddly)
    if not out["search_query"]:
        out["search_query"] = default_settings()["search_query"]

    return out


def load_settings() -> Dict[str, Any]:
    """
    Returns persisted overrides (possibly empty), validated/coerced.
    """
    try:
        with open(RUNTIME_SETTINGS_PATH, "r", encoding="utf-8") as f:
            raw = json.load(f) or {}
        if not isinstance(raw, dict):
            raw = {}
    except FileNotFoundError:
        raw = {}
    except Exception:
        raw = {}
    return _coerce_and_validate(raw)


def save_settings(new_values: Dict[str, Any]) -> Dict[str, Any]:
    """
    Persists overrides and returns the effective (validated) settings.
    """
    effective = _coerce_and_validate(new_values or {})
    tmp = RUNTIME_SETTINGS_PATH + ".tmp"
    os.makedirs(os.path.dirname(RUNTIME_SETTINGS_PATH) or ".", exist_ok=True)
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(effective, f, indent=2, sort_keys=True)
        f.write("\n")
    os.replace(tmp, RUNTIME_SETTINGS_PATH)
    return effective

