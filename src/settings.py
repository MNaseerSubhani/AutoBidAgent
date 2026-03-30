"""Runtime overrides for a subset of config (Telegram-controlled). Defaults live in configs.config."""
import json
import os
from pathlib import Path

import configs.config as _base

CONFIG_DIR = Path(__file__).resolve().parent.parent / "configs"
RUNTIME_OVERRIDES_PATH = CONFIG_DIR / "runtime_overrides.json"

_KEYS = frozenset(
    {"LIMIT", "MAX_BID_ON_PROJECT", "PROJECT_AGE", "AUTO_BID", "MIN_SCORE"}
)


def _read_overrides() -> dict:
    if not RUNTIME_OVERRIDES_PATH.exists():
        return {}
    try:
        with open(RUNTIME_OVERRIDES_PATH, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def _write_overrides(data: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = RUNTIME_OVERRIDES_PATH.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, RUNTIME_OVERRIDES_PATH)


def get(key: str):
    """Effective value: JSON override if present, else configs.config default."""
    if key not in _KEYS:
        return getattr(_base, key, None)
    ov = _read_overrides()
    if key in ov:
        return ov[key]
    return getattr(_base, key)


def set_value(key: str, value) -> None:
    if key not in _KEYS:
        raise ValueError(f"Unknown key: {key}. Allowed: {sorted(_KEYS)}")
    ov = _read_overrides()
    ov[key] = value
    _write_overrides(ov)


def all_effective() -> dict:
    return {k: get(k) for k in sorted(_KEYS)}


def parse_bool(s: str) -> bool:
    t = s.strip().lower()
    if t in ("1", "true", "yes", "on"):
        return True
    if t in ("0", "false", "no", "off"):
        return False
    raise ValueError("use true or false")


def coerce_and_validate(key: str, raw: str):
    raw = raw.strip()
    if key == "AUTO_BID":
        return parse_bool(raw)
    v = int(raw)
    if key == "MIN_SCORE" and not 0 <= v <= 100:
        raise ValueError("MIN_SCORE must be 0–100")
    if key in ("LIMIT", "MAX_BID_ON_PROJECT", "PROJECT_AGE") and v < 1:
        raise ValueError(f"{key} must be >= 1")
    return v
