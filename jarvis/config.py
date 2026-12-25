"""Settings: reads the .env file and the environment, and holds the constants used everywhere."""
import os
from pathlib import Path

from dotenv import dotenv_values

# Project root folder (the folder that contains main.py)
BASE_DIR = Path(__file__).resolve().parent.parent

# On your computer the values come from the .env file. On a server (such as Render) there is
# no .env file, so the same names are also read from the real environment, which wins.
ENV_NAMES = ("GroqAPIKey", "GroqModel", "JARVIS_PASSCODE", "DefaultCity", "FlaskSecretKey")

env_vars = dict(dotenv_values(BASE_DIR / ".env"))
for _name in ENV_NAMES:
    if os.environ.get(_name):
        env_vars[_name] = os.environ[_name]

GROQ_API_KEY = env_vars.get("GroqAPIKey")
GROQ_MODEL = env_vars.get("GroqModel", "openai/gpt-oss-20b")
PASSCODE = env_vars.get("JARVIS_PASSCODE")
DEFAULT_CITY = env_vars.get("DefaultCity", "Jaipur")

WAKE_WORD = "jarvis"
TIMEZONE = "Asia/Kolkata"

STARTUP_SOUND = BASE_DIR / "startup.mp3"
SCREENSHOT_DIR = BASE_DIR / "Screenshots"


def _whole_number(name, default):
    try:
        return max(0, int(os.environ.get(name, default)))
    except ValueError:
        return default


# ---------- Online demo settings (all off by default, so your own computer is unaffected) ----------

DEMO_MODE = os.environ.get("PYJARVIS_DEMO") == "1"                          # one private database per visitor
SECURE_COOKIES = os.environ.get("PYJARVIS_SECURE_COOKIES") == "1"           # only for sites served over https
AI_DAILY_LIMIT = _whole_number("PYJARVIS_AI_DAILY_LIMIT", 150)              # AI answers per day, all visitors
