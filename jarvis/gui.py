"""Chat window built with Tkinter."""
import threading
import tkinter as tk
from tkinter import scrolledtext

from jarvis.ai import chat_with_groq
from jarvis.speech import speak


def start_chat_gui():
    def send():
        user_msg = input_box.get()
        if user_msg.strip():
            chat_area.insert(tk.END, f"You: {user_msg}\n")
            input_box.delete(0, tk.END)
            response = chat_with_groq(user_msg)
            chat_area.insert(tk.END, f"Jarvis: {response}\n\n")
            threading.Thread(target=speak, args=(response,), daemon=True).start()

    gui = tk.Tk()
    gui.title("Jarvis Chat")
    gui.geometry("500x600")

    chat_area = scrolledtext.ScrolledText(gui, wrap=tk.WORD)
    chat_area.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)

    input_box = tk.Entry(gui)
    input_box.pack(fill=tk.X, padx=10, pady=5)
    input_box.bind("<Return>", lambda e: send())

    send_button = tk.Button(gui, text="Send", command=send)
    send_button.pack(pady=5)

    gui.mainloop()