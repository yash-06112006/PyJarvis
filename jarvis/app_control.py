"""A shared signal for closing the whole app (the chat window and voice mode)."""
import threading

quit_event = threading.Event()


def request_quit():
    quit_event.set()