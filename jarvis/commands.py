"""Commands: everything Jarvis can do on the computer (open apps, search, time...)."""
import os
import subprocess
import webbrowser
from datetime import datetime

import pyautogui
import pytz

from jarvis.config import SCREENSHOT_DIR, TIMEZONE
from jarvis.speech import listen, speak


def tell_time():
    now = datetime.now(pytz.timezone(TIMEZONE))
    speak(f"The current time is {now.strftime('%I:%M %p')}")


def tell_date():
    now = datetime.now(pytz.timezone(TIMEZONE))
    speak(f"Today's date is {now.strftime('%B %d, %Y')}")


def open_app(command):
    apps = {
        "chrome": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        "notepad": "notepad.exe",
        "calculator": "calc.exe",
        "file explorer": "explorer.exe",
        "command prompt": "cmd.exe",
    }

    if any(name in command for name in ["whatsapp", "whats app", "angry birds"]):
        try:
            os.system("start shell:AppsFolder\\5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App")
            speak("Opening WhatsApp")
        except Exception as e:
            speak(f"Sorry, I couldn't open WhatsApp. Error: {str(e)}")
        return True

    for key in apps:
        if key in command:
            try:
                subprocess.Popen(apps[key])
                speak(f"Opening {key}")
                return True
            except Exception as e:
                speak(f"Sorry, I couldn't open {key}. Error: {str(e)}")
                return True

    if "youtube" in command:
        speak("What do you want to watch on YouTube?")
        query = listen()
        if query:
            url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}"
            webbrowser.open(url)
            speak(f"Searching YouTube for {query}")
        else:
            webbrowser.open("https://www.youtube.com")
            speak("Opening YouTube")
        return True

    if "google" in command:
        speak("What should I search on Google?")
        query = listen()
        if query:
            if "wikipedia" in query:
                topic = query.replace("wikipedia", "").strip()
                url = f"https://en.wikipedia.org/wiki/{topic.replace(' ', '_')}"
                webbrowser.open(url)
                speak(f"Opening Wikipedia page for {topic}")
            else:
                url = f"https://www.google.com/search?q={query.replace(' ', '+')}"
                webbrowser.open(url)
                speak(f"Searching Google for {query}")
        else:
            webbrowser.open("https://www.google.com")
            speak("Opening Google")
        return True

    if "screenshot" in command:
        now = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        os.makedirs(SCREENSHOT_DIR, exist_ok=True)
        filepath = os.path.join(SCREENSHOT_DIR, f"screenshot_{now}.png")
        pyautogui.screenshot(filepath)
        speak(f"Screenshot taken and saved as {filepath}")
        return True

    if "time" in command:
        tell_time()
        return True

    if "date" in command:
        tell_date()
        return True

    return False