"""Start PyJarvis: the voice assistant runs in the background, the chat window in front."""
import os
import threading

from jarvis.assistant import run_jarvis
from jarvis.gui import start_chat_gui

if __name__ == "__main__":
    jarvis_thread = threading.Thread(target=run_jarvis, daemon=True)
    jarvis_thread.start()

    start_chat_gui()
    jarvis_thread.join()
    os._exit(0)