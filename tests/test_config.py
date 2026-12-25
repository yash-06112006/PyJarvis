"""Tests for reading settings from the environment (used by the online demo).
Each check runs in a fresh program, because the values are read once at start-up."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OWN_NAMES = ("PYJARVIS_", "GroqAPIKey", "GroqModel", "JARVIS_PASSCODE", "DefaultCity", "FlaskSecretKey")


def config_value(expression, **env):
    clean = {k: v for k, v in os.environ.items() if not k.startswith(OWN_NAMES)}
    clean.update(env)
    code = f"from jarvis import config; print({expression})"
    result = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=clean, capture_output=True, text=True, check=True)
    return result.stdout.strip()


# ---------- Values from the environment win over the .env file ----------

def test_environment_values_are_used():
    assert config_value("config.GROQ_API_KEY", GroqAPIKey="env-key") == "env-key"
    assert config_value("config.GROQ_MODEL", GroqModel="env-model") == "env-model"
    assert config_value("config.PASSCODE", JARVIS_PASSCODE="1234") == "1234"
    assert config_value("config.DEFAULT_CITY", DefaultCity="Pune") == "Pune"
    assert config_value("config.env_vars['FlaskSecretKey']", FlaskSecretKey="secret") == "secret"


def test_an_empty_environment_value_is_ignored():
    assert config_value("config.GROQ_MODEL", GroqModel="") not in ("", "None")


# ---------- Demo switches ----------

def test_demo_mode_is_off_unless_switched_on():
    assert config_value("config.DEMO_MODE") == "False"
    assert config_value("config.DEMO_MODE", PYJARVIS_DEMO="0") == "False"
    assert config_value("config.DEMO_MODE", PYJARVIS_DEMO="yes") == "False"     # only "1" counts
    assert config_value("config.DEMO_MODE", PYJARVIS_DEMO="1") == "True"


def test_secure_cookies_are_off_unless_switched_on():
    assert config_value("config.SECURE_COOKIES") == "False"
    assert config_value("config.SECURE_COOKIES", PYJARVIS_SECURE_COOKIES="1") == "True"


def test_daily_ai_limit():
    assert config_value("config.AI_DAILY_LIMIT") == "150"
    assert config_value("config.AI_DAILY_LIMIT", PYJARVIS_AI_DAILY_LIMIT="20") == "20"
    assert config_value("config.AI_DAILY_LIMIT", PYJARVIS_AI_DAILY_LIMIT="not a number") == "150"
    assert config_value("config.AI_DAILY_LIMIT", PYJARVIS_AI_DAILY_LIMIT="-5") == "0"   # never negative
