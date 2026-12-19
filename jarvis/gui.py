"""Chat window built with Tkinter."""
import threading
import tkinter as tk
from tkinter import scrolledtext

from jarvis.ai import chat_with_groq
from jarvis.commands import run_command
from jarvis.speech import messages, speak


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
        gui.after(200, poll_messages)

    def handle_message(user_msg):
        if not run_command(user_msg):
            speak(chat_with_groq(user_msg))

    def send(event=None):
        user_msg = input_box.get().strip()
        if user_msg:
            show("You", user_msg)
            input_box.delete(0, tk.END)
            threading.Thread(target=handle_message, args=(user_msg,), daemon=True).start()

    gui = tk.Tk()
    gui.title("Jarvis Chat")
    gui.geometry("500x600")

    chat_area = scrolledtext.ScrolledText(gui, wrap=tk.WORD)
    chat_area.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)

    input_box = tk.Entry(gui)
    input_box.pack(fill=tk.X, padx=10, pady=5)
    input_box.bind("<Return>", send)

    send_button = tk.Button(gui, text="Send", command=send)
    send_button.pack(pady=5)

    chat_area.config(state="disabled")
    input_box.focus_set()
    poll_messages()
    gui.mainloop()