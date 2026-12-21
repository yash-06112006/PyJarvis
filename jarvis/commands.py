"""Commands: everything Jarvis can do on the computer.

Every skill is a small function marked with @command(...). The words inside
the brackets are the phrases that trigger it. To add a new skill, write a new
function with @command and nothing else needs to change.
"""
import logging
import os
import re
import subprocess
import webbrowser
from datetime import datetime

import pytz

from jarvis import database as db
from jarvis import settings
from jarvis.config import SCREENSHOT_DIR, TIMEZONE
from jarvis.speech import MicrophoneError, is_capturing, listen, speak, stop_speaking

log = logging.getLogger(__name__)

# The registry: lists of (trigger phrases, function). The first match wins.
# Skills marked priority=True are checked before all the others.
PRIORITY_COMMANDS = []
COMMANDS = []


def command(*phrases, priority=False, local_only=False):
    """Decorator that registers a function for the given trigger phrases.

    local_only=True marks skills that control this computer (open apps, screenshots...).
    They only work in the desktop app, not in the web dashboard.
    """
    def decorator(func):
        func.local_only = local_only
        (PRIORITY_COMMANDS if priority else COMMANDS).append((phrases, func))
        return func
    return decorator


def _matches(phrase, text):
    """True if the phrase appears in the text as whole words, ignoring case."""
    return re.search(rf"\b{re.escape(phrase)}\b", text, re.IGNORECASE) is not None


def run_command(text):
    """Run the first skill whose phrase appears in text. Returns True if one ran."""
    for phrases, func in PRIORITY_COMMANDS + COMMANDS:
        if any(_matches(phrase, text) for phrase in phrases):
            log.info("Running skill: %s", func.__name__)
            if func.local_only and is_capturing():
                speak("That command only works in the desktop app.")
                return True
            try:
                func(text)
            except MicrophoneError:
                log.warning("Skill %s needs the microphone, which is not available", func.__name__)
                speak("I can't use the microphone right now.")
            except Exception:
                log.exception("Skill %s failed", func.__name__)
                speak("Sorry, something went wrong with that command. The details are in the log file.")
            return True
    log.info("No skill matched, so the text goes to the AI")
    return False


# ---------- Opening apps ----------

def _launch_whatsapp():
    os.system("start shell:AppsFolder\\5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App")


def _launcher(path):
    return lambda: subprocess.Popen(path)


# name: (spoken aliases, function that opens it)
APPS = {
    "WhatsApp": (["whatsapp", "whats app", "angry birds"], _launch_whatsapp),
    "Chrome": (["chrome"], _launcher(r"C:\Program Files\Google\Chrome\Application\chrome.exe")),
    "Notepad": (["notepad", "note pad"], _launcher("notepad.exe")),
    "Calculator": (["calculator"], _launcher("calc.exe")),
    "File Explorer": (["file explorer", "explorer"], _launcher("explorer.exe")),
    "Command Prompt": (["command prompt"], _launcher("cmd.exe")),
}


def _register_app(name, aliases, launch):
    @command(*aliases, local_only=True)
    def open_this_app(text):
        try:
            launch()
            speak(f"Opening {name}")
        except Exception:
            log.exception("Could not open %s", name)
            speak(f"Sorry, I couldn't open {name}.")

    open_this_app.__name__ = "open_" + name.lower().replace(" ", "_")


for _name, (_aliases, _launch) in APPS.items():
    _register_app(_name, _aliases, _launch)


# ---------- Web searches ----------

@command("youtube", local_only=True)
def youtube(text):
    speak("What do you want to watch on YouTube?")
    query = listen()
    if query:
        webbrowser.open(f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}")
        speak(f"Searching YouTube for {query}")
    else:
        webbrowser.open("https://www.youtube.com")
        speak("Opening YouTube")


@command("google", local_only=True)
def google(text):
    speak("What should I search on Google?")
    query = listen()
    if not query:
        webbrowser.open("https://www.google.com")
        speak("Opening Google")
    elif "wikipedia" in query:
        topic = query.replace("wikipedia", "").strip()
        webbrowser.open(f"https://en.wikipedia.org/wiki/{topic.replace(' ', '_')}")
        speak(f"Opening Wikipedia page for {topic}")
    else:
        webbrowser.open(f"https://www.google.com/search?q={query.replace(' ', '+')}")
        speak(f"Searching Google for {query}")


# ---------- Utilities ----------

@command("screenshot", local_only=True)
def screenshot(text):
    import pyautogui  # only needed here, so the web dashboard can run without it

    now = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    filepath = os.path.join(SCREENSHOT_DIR, f"screenshot_{now}.png")
    pyautogui.screenshot(filepath)
    speak(f"Screenshot taken and saved as {filepath}")


@command("time")
def tell_time(text):
    now = datetime.now(pytz.timezone(TIMEZONE))
    speak(f"The current time is {now.strftime('%I:%M %p')}")


@command("date")
def tell_date(text):
    now = datetime.now(pytz.timezone(TIMEZONE))
    speak(f"Today's date is {now.strftime('%B %d, %Y')}")


@command("who are you", "your name")
def introduce(text):
    speak(f"I am {settings.get('assistant_name')}, your Python personal assistant.")


@command("stop talking", "stop speaking", "be quiet", "shut up", local_only=True)
def stop_talking(text):
    stop_speaking()


@command("open chat", "chat window", local_only=True)
def chat_window(text):
    speak("The chat window is already open.")


@command("forget our conversation", "forget this conversation", "clear chat history",
         "clear history", "new conversation")
def forget_conversation(text):
    removed = db.clear_chat_history()
    speak("Okay, I have cleared our conversation." if removed else "There was nothing to clear.")


# Load the other skill files so they register themselves (keep these last).
from jarvis import notes_skills  # noqa: E402,F401
from jarvis import reminder_skills  # noqa: E402,F401
from jarvis import api_skills  # noqa: E402,F401
from jarvis import settings_skills  # noqa: E402,F401