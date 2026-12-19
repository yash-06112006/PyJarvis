"""The main assistant loop: passcode check, then listen and respond."""
import os

from playsound import playsound

from jarvis import settings
from jarvis.ai import chat_with_groq
from jarvis.commands import run_command
from jarvis.config import PASSCODE, STARTUP_SOUND
from jarvis.speech import listen, speak


def authenticate_passcode(max_attempts=3):
    for _ in range(max_attempts):
        speak("Please say the passcode to activate " + settings.get("assistant_name") + ".")
        attempt = listen()
        if PASSCODE and attempt.replace(" ", "") == PASSCODE:
            speak("Access granted. Welcome back.")
            return True
        speak("Access denied. Incorrect passcode.")
    speak("Voice mode is off. You can still type commands in the chat window.")
    return False


def run_jarvis():
    if not authenticate_passcode():
        return

    if os.path.exists(STARTUP_SOUND):
        playsound(str(STARTUP_SOUND))

    speak("How can I assist you today?")

    while True:
        command = listen()
        wake_word = settings.get("wake_word")

        if wake_word in command:
            command = command.replace(wake_word, "").strip()

            if command in ("stop", "stop jarvis") or command.startswith(("exit", "shutdown", "goodbye")):
                speak("Shutting down. Goodbye!")
                break

            elif run_command(command):
                continue

            elif command:
                response = chat_with_groq(command)
                speak(response)