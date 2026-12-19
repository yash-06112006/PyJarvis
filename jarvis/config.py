"""Settings: reads the .env file and holds the constants used everywhere."""
from pathlib import Path

from dotenv import dotenv_values

# Project root folder (the folder that contains main.py)
BASE_DIR = Path(__file__).resolve().parent.parent

env_vars = dotenv_values(BASE_DIR / ".env")

GROQ_API_KEY = env_vars.get("GroqAPIKey")
GROQ_MODEL = env_vars.get("GroqModel", "openai/gpt-oss-20b")
PASSCODE = env_vars.get("JARVIS_PASSCODE")
DEFAULT_CITY = env_vars.get("DefaultCity", "Jaipur")

WAKE_WORD = "jarvis"
TIMEZONE = "Asia/Kolkata"

STARTUP_SOUND = BASE_DIR / "startup.mp3"
SCREENSHOT_DIR = BASE_DIR / "Screenshots"