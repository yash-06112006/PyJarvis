"""Reminder checker: a background thread that speaks reminders when they are due."""
import threading
import time
from datetime import datetime, timedelta

from jarvis import database as db
from jarvis.speech import speak

CHECK_EVERY = 5                       # seconds between checks
MISSED_AFTER = timedelta(minutes=2)   # older than this means it was missed while Jarvis was off


def check_once():
    for reminder in db.get_due_reminders():
        db.mark_reminder_done(reminder["id"])  # mark first, so it can never fire twice
        due = datetime.strptime(reminder["remind_at"], db.TIME_FORMAT)
        if db.now() - due > MISSED_AFTER:
            speak(f"You missed a reminder: {reminder['message']}")
        else:
            speak(f"Reminder: {reminder['message']}")


def _loop():
    while True:
        try:
            check_once()
        except Exception as e:
            print(f"Reminder checker error: {e}")
        time.sleep(CHECK_EVERY)


def start_reminder_checker():
    threading.Thread(target=_loop, daemon=True).start()