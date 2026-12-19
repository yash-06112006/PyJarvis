"""Chat window built with Tkinter."""
import logging
import threading
import tkinter as tk
from tkinter import scrolledtext

from jarvis import settings
from jarvis.ai import chat_with_groq
from jarvis.app_control import quit_event, request_quit
from jarvis.commands import run_command
from jarvis.speech import messages, speak, stop_speaking

log = logging.getLogger(__name__)

STOP_WORDS = {"stop", "quiet", "enough", "stop talking", "stop speaking"}
QUIT_WORDS = {"close", "exit", "quit", "bye", "goodbye", "shutdown", "stop jarvis"}


def start_chat_gui():
    def show(sender, text):
        chat_area.config(state="normal")
        chat_area.insert(tk.END, f"{sender}: {text}\n\n")
        chat_area.see(tk.END)
        chat_area.config(state="disabled")

    def poll_messages():
        """Show everything Jarvis says (typed or voice) in the chat area."""
        while not messages.empty():
            show("Jarvis", messages.get())
        if quit_event.is_set():
            gui.destroy()
            return
        gui.after(200, poll_messages)

    def say_goodbye():
        stop_speaking()  # cut off anything still being read
        speaker = threading.Thread(target=speak, args=("Goodbye!",), daemon=True)
        speaker.start()
        speaker.join(timeout=5)  # never wait more than 5 seconds
        request_quit()

    def on_window_close():
        stop_speaking()
        request_quit()
        gui.destroy()

    def handle_message(user_msg):
        try:
            if not run_command(user_msg):
                speak(chat_with_groq(user_msg))
        except Exception:
            log.exception("Error while handling a typed message")
            speak("Sorry, something went wrong. The details are in the log file.")

    def send(event=None):
        user_msg = input_box.get().strip()
        if not user_msg:
            return
        input_box.delete(0, tk.END)
        if user_msg.lower() in STOP_WORDS:
            stop_speaking()
            return
        show("You", user_msg)
        if user_msg.lower() in QUIT_WORDS:
            threading.Thread(target=say_goodbye, daemon=True).start()
            return
        threading.Thread(target=handle_message, args=(user_msg,), daemon=True).start()

    gui = tk.Tk()
    gui.protocol("WM_DELETE_WINDOW", on_window_close)
    gui.report_callback_exception = lambda *error: log.error("Chat window error", exc_info=error)
    gui.title(f"{settings.get('assistant_name')} Chat")
    gui.geometry("500x600")

    chat_area = scrolledtext.ScrolledText(gui, wrap=tk.WORD)
    chat_area.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)

    input_box = tk.Entry(gui)
    input_box.pack(fill=tk.X, padx=10, pady=5)
    input_box.bind("<Return>", send)

    buttons = tk.Frame(gui)
    buttons.pack(pady=5)
    tk.Button(buttons, text="Send", width=10, command=send).pack(side=tk.LEFT, padx=5)
    tk.Button(buttons, text="Stop speaking", width=14, command=stop_speaking).pack(side=tk.LEFT, padx=5)

    gui.bind("<Escape>", lambda event: stop_speaking())

    chat_area.config(state="disabled")
    input_box.focus_set()
    poll_messages()
    gui.mainloop()