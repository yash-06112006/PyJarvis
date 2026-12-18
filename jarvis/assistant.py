"""The main assistant loop: passcode check, then listen and respond."""
import os

from playsound import playsound

from jarvis.ai import chat_with_groq
from jarvis.commands import run_command
from jarvis.config import PASSCODE, STARTUP_SOUND, WAKE_WORD
from jarvis.gui import start_chat_gui
from jarvis.speech import listen, speak


def authenticate_passcode():
    speak("Please say the passcode to activate Jarvis.")
    attempt = listen()
    if PASSCODE and attempt.replace(" ", "") == PASSCODE:
        speak("Access granted. Welcome back.")
        return True
    speak("Access denied. Incorrect passcode.")
    return False


def run_jarvis():
    if not authenticate_passcode():
        return

    if os.path.exists(STARTUP_SOUND):
        playsound(str(STARTUP_SOUND))

    speak("How can I assist you today?")

    while True:
        command = listen()

        if WAKE_WORD in command:
            command = command.replace(WAKE_WORD, "").strip()

            if any(kw in command for kw in ["stop", "exit", "shutdown"]):
                speak("Shutting down. Goodbye!")
                break

            elif "chat" in command:
                speak("Opening chat window.")
                start_chat_gui()
                continue

            elif run_command(command):
                continue

            elif command:
                response = chat_with_groq(command)
                speak(response)