"""Fills the database with sample notes, tasks and reminders, for screenshots and demos.

Use a separate database file so your own notes stay private. On Windows:

    set PYJARVIS_DB=demo.db
    python scripts/seed_demo_data.py
    python app.py

Nothing is added if the database already has data. Use --force to add the samples anyway.
"""
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # lets this script import the jarvis package

from jarvis import database as db  # noqa: E402

SAMPLE_NOTES = [
    "Project demo on Friday: show the voice assistant, the web dashboard and the tests",
    "Read chapter 4 of the computer networks book",
    "Groceries: milk, eggs, bread",
]
SAMPLE_TASKS = [
    "Finish the lab report",
    "Push the latest code to GitHub",
    "Practise two coding problems",
]
SAMPLE_DONE_TASKS = ["Install Python 3.11"]


def seed(force=False):
    """Adds the sample data. Returns False (and does nothing) if the database already has data."""
    db.init_db()
    already_has_data = db.get_notes() or db.get_todos(include_done=True) or db.get_pending_reminders()
    if already_has_data and not force:
        return False

    for text in SAMPLE_NOTES:
        db.add_note(text)
    for task in SAMPLE_TASKS:
        db.add_todo(task)
    for task in SAMPLE_DONE_TASKS:
        db.complete_todo(db.add_todo(task))

    now = db.now()
    tomorrow_ten = (now + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
    day_after_five = (now + timedelta(days=2)).replace(hour=17, minute=0, second=0, microsecond=0)
    db.add_reminder("Drink water", now + timedelta(minutes=25))
    db.add_reminder("Team meeting", tomorrow_ten)
    db.add_reminder("Submit the assignment", day_after_five)
    return True


if __name__ == "__main__":
    if seed(force="--force" in sys.argv):
        print(f"Sample data added to {db.DB_PATH}")
    else:
        print(f"{db.DB_PATH} already has data. Use --force to add the samples anyway.")
