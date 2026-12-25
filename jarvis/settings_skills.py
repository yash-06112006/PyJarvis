"""Skills for changing and showing settings."""
import re

from jarvis import demo, settings
from jarvis.commands import command
from jarvis.speech import speak

SET_CITY = ["set my city", "change my city", "set city", "change city", "my city is"]
MUTE = ["mute", "turn off voice", "voice off", "be silent"]
UNMUTE = ["unmute", "turn on voice", "voice on", "speak again"]
SHOW_SETTINGS = ["show my settings", "show settings", "my settings"]

ACCENT_NAMES = {
    "co.in": "Indian", "com": "American", "co.uk": "British", "com.au": "Australian",
    "ca": "Canadian", "ie": "Irish", "co.za": "South African",
}


def _locked_in_demo():
    """In the online demo the settings are shared by everybody, so nobody may change them."""
    if demo.is_active():
        speak("Settings can't be changed in the online demo.")
        return True
    return False


@command(*SET_CITY, priority=True)
def set_city(text):
    if _locked_in_demo():
        return
    city = ""
    for phrase in SET_CITY:
        match = re.search(rf"\b{re.escape(phrase)}\b\s*(.*)", text, re.IGNORECASE)
        if match:
            city = re.sub(r"^(to|as|is)\s+", "", match.group(1).strip(), flags=re.IGNORECASE)
            break
    city = city.replace("?", "").strip()
    if not city:
        speak("Which city? For example, say set my city to Jaipur.")
    elif settings.set_value("default_city", city.title()):
        speak(f"Okay, your default city is now {city.title()}.")
    else:
        speak("Sorry, I couldn't save that city.")


@command(*UNMUTE, priority=True)
def unmute(text):
    if _locked_in_demo():
        return
    settings.set_value("speak_replies", True)
    speak("I can speak again.")


@command(*MUTE, priority=True)
def mute(text):
    if _locked_in_demo():
        return
    speak("Okay, I will stay quiet. Say or type unmute to hear me again.")
    settings.set_value("speak_replies", False)


@command(*SHOW_SETTINGS, priority=True)
def show_settings(text):
    s = settings.all_settings()
    speak(
        f"My name is {s['assistant_name']} and my wake word is {s['wake_word']}. "
        f"Your default city is {s['default_city']}. "
        f"Voice is {'on' if s['speak_replies'] else 'muted'} with an {ACCENT_NAMES.get(s['voice_accent'], s['voice_accent'])} accent. "
        f"I remember the last {s['history_limit']} messages and read {s['news_count']} headlines."
    )