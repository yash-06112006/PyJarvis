"""Skills for reminders and timers."""
import re
from datetime import datetime

from jarvis import database as db
from jarvis.commands import command
from jarvis.notes_skills import _find_number
from jarvis.speech import listen, speak
from jarvis.timeparse import find_time

ADD_REMINDER = ["remind me", "set a reminder", "set reminder", "add a reminder", "add reminder"]
TIMER = ["set a timer", "set timer", "start a timer", "start timer", "timer for"]
SHOW_REMINDERS = ["show my reminders", "show reminders", "list reminders", "what are my reminders", "my reminders"]
DELETE_REMINDER = ["delete reminder", "cancel reminder", "remove reminder"]

HELP = "Try: remind me in 10 minutes to drink water, or remind me at 5 pm to call mom."


def describe(when):
    """Say a datetime in a friendly way, like 'today at 05:30 PM'."""
    today = db.now().date()
    clock = when.strftime("%I:%M %p")
    if when.date() == today:
        return f"today at {clock}"
    if (when.date() - today).days == 1:
        return f"tomorrow at {clock}"
    return when.strftime("%B %d at ") + clock


def _clean_message(text):
    for trigger in ADD_REMINDER:
        text = re.sub(rf"\b{re.escape(trigger)}\b", " ", text, count=1, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text).strip(" ,.")
    return re.sub(r"^(to|that|about)\s+", "", text, flags=re.IGNORECASE)


@command(*ADD_REMINDER, priority=True)
def add_reminder(text):
    when, rest = find_time(text, db.now())
    if when is None:
        speak(f"I couldn't understand the time. {HELP}")
        return
    message = _clean_message(rest)
    if not message:
        speak("What should I remind you about?")
        message = listen()
    if not message:
        speak("I didn't catch that. Please try again.")
        return
    reminder_id = db.add_reminder(message, when)
    speak(f"Okay, reminder {reminder_id} is set for {describe(when)}: {message}.")


@command(*TIMER, priority=True)
def set_timer(text):
    when, _ = find_time(text, db.now())
    if when is None:
        speak("For how long? For example, say set a timer for 5 minutes.")
        return
    reminder_id = db.add_reminder("your timer is up", when)
    speak(f"Timer {reminder_id} is set for {describe(when)}.")


@command(*SHOW_REMINDERS, priority=True)
def show_reminders(text):
    reminders = db.get_pending_reminders()
    if not reminders:
        speak("You have no upcoming reminders.")
        return
    lines = []
    for r in reminders[:10]:
        when = datetime.strptime(r["remind_at"], db.TIME_FORMAT)
        lines.append(f"Reminder {r['id']}: {r['message']}, {describe(when)}.")
    speak(f"You have {len(reminders)} upcoming reminders. " + " ".join(lines))


@command(*DELETE_REMINDER, priority=True)
def delete_reminder(text):
    number = _find_number(text)
    if number is None:
        speak("Which reminder? For example, say delete reminder 2.")
    elif db.delete_reminder(number):
        speak(f"Deleted reminder {number}.")
    else:
        speak(f"I couldn't find reminder {number}.")