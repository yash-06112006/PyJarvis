"""The main assistant loop: passcode check, then listen and respond."""
import logging
import os
import time

from playsound import playsound

from jarvis import settings
from jarvis.ai import chat_with_groq
from jarvis.app_control import request_quit
from jarvis.commands import run_command
from jarvis.config import PASSCODE, STARTUP_SOUND
from jarvis.speech import MicrophoneError, listen, speak

log = logging.getLogger(__name__)

MAX_FAILURES = 5  # errors in a row before voice mode switches itself off

# Saying one of these (after the wake word) closes the whole app
QUIT_EXACT = ("stop", "stop jarvis", "close", "close jarvis", "quit", "bye")
QUIT_START = ("exit", "shutdown", "goodbye")


def authenticate_passcode(max_attempts=3):
    for _ in range(max_attempts):
        speak("Please say the passcode to activate " + settings.get("assistant_name") + ".")
        attempt = listen()
        if PASSCODE and attempt.replace(" ", "") == PASSCODE:
            speak("Access granted. Welcome back.")
            return True
        log.warning("Wrong passcode attempt")
        speak("Access denied. Incorrect passcode.")
    speak("Voice mode is off. You can still type commands in the chat window.")
    return False


def _voice_loop():
    if not authenticate_passcode():
        return

    if os.path.exists(STARTUP_SOUND):
        playsound(str(STARTUP_SOUND))

    speak("How can I assist you today?")
    failures = 0

    while True:
        try:
            command = listen()
            failures = 0
            wake_word = settings.get("wake_word")

            if wake_word in command:
                command = command.replace(wake_word, "").strip()

                if command in QUIT_EXACT or command.startswith(QUIT_START):
                    speak("Shutting down. Goodbye!")
                    request_quit()
                    break

                elif run_command(command):
                    continue

                elif command:
                    speak(chat_with_groq(command))
        except MicrophoneError:
            raise
        except Exception:
            failures += 1
            log.exception("Error in the voice loop (%s in a row)", failures)
            if failures >= MAX_FAILURES:
                speak("Voice mode keeps failing, so I am turning it off. You can still type commands.")
                return
            speak("Sorry, something went wrong. I am still listening.")
            time.sleep(1)


def run_jarvis():
    """Voice mode. If anything goes wrong, only voice mode stops: typing keeps working."""
    log.info("Voice mode starting")
    try:
        _voice_loop()
    except MicrophoneError as error:
        log.error("Microphone problem: %s", error)
        speak("I can't use the microphone, so voice mode is off. You can still type commands in the chat window.")
    except Exception:
        log.exception("Voice mode crashed")
        speak("Voice mode stopped because of an error. You can still type commands in the chat window.")
    log.info("Voice mode ended")