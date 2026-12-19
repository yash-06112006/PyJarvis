"""Start PyJarvis: the voice assistant runs in the background, the chat window in front."""
import logging
import os
import threading

from jarvis.log import setup_logging

setup_logging()

from jarvis.assistant import run_jarvis  # noqa: E402
from jarvis.database import init_db  # noqa: E402
from jarvis.gui import start_chat_gui  # noqa: E402
from jarvis.reminders import start_reminder_checker  # noqa: E402

log = logging.getLogger("jarvis.main")

if __name__ == "__main__":
    log.info("PyJarvis is starting")
    init_db()
    start_reminder_checker()

    jarvis_thread = threading.Thread(target=run_jarvis, daemon=True)
    jarvis_thread.start()

    start_chat_gui()  # returns when the window is closed
    log.info("PyJarvis is closing")
    os._exit(0)  # also ends the voice thread, so the terminal is free again