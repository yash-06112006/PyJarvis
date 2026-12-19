"""Settings: user choices stored in settings.json (created automatically).

Other files read a setting with settings.get("name"). Change a setting by
editing settings.json or by using a voice or typed command.
"""
import json
import threading

from jarvis.config import BASE_DIR, DEFAULT_CITY

SETTINGS_PATH = BASE_DIR / "settings.json"

DEFAULTS = {
    "assistant_name": "Jarvis",
    "wake_word": "jarvis",
    "default_city": DEFAULT_CITY,
    "voice_accent": "co.in",   # co.in = Indian English, com = US, co.uk = British, com.au = Australian
    "speak_slowly": False,
    "speak_replies": True,     # False = muted (answers still appear in the chat window)
    "history_limit": 10,       # earlier messages sent to the AI with each question
    "news_count": 5,           # headlines read out
}

ACCENTS = {"com", "co.uk", "com.au", "co.in", "ca", "ie", "co.za"}

_lock = threading.Lock()
_cache = None


_INVALID = object()


def _check(key, value):
    """Return the cleaned value, or _INVALID if it is not allowed for this setting."""
    default = DEFAULTS[key]
    if type(value) is not type(default):
        return _INVALID
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return _INVALID
        if key == "wake_word":
            value = value.lower()
        if key == "voice_accent" and value not in ACCENTS:
            return _INVALID
    elif isinstance(value, int) and not isinstance(value, bool) and value < 1:
        return _INVALID
    return value


def _clean(data):
    """Keep only valid values; anything missing or not valid uses the default."""
    result = {}
    for key, default in DEFAULTS.items():
        checked = _check(key, data.get(key, default))
        result[key] = default if checked is _INVALID else checked
    return result


def _save(data):
    SETTINGS_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _load():
    global _cache
    if _cache is not None:
        return _cache
    try:
        data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        _cache = dict(DEFAULTS)
        _save(_cache)
        return _cache
    except (ValueError, OSError):
        print("⚠️ settings.json could not be read, using the default settings.")
        _cache = dict(DEFAULTS)  # the broken file is left alone so you can fix it
        return _cache
    _cache = _clean(data if isinstance(data, dict) else {})
    return _cache


def get(key):
    with _lock:
        return _load()[key]


def set_value(key, value):
    """Change one setting and save it. Returns False if the key or value is not valid."""
    with _lock:
        current = _load()
        if key not in DEFAULTS:
            return False
        checked = _check(key, value)
        if checked is _INVALID:
            return False
        current[key] = checked
        _save(current)
        return True


def all_settings():
    with _lock:
        return dict(_load())