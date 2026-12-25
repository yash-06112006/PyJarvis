"""Online demo support: sample data, one private database per visitor, and the demo-mode flag."""
import contextvars
import os
import re
import secrets
import tempfile
import threading
import time
from datetime import timedelta
from pathlib import Path

from jarvis import database as db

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


# ---------- The demo-mode flag (so skills can tell they are running in the online demo) ----------

_active = contextvars.ContextVar("pyjarvis_demo_active", default=False)


def is_active():
    return _active.get()


def activate():
    return _active.set(True)


def deactivate(token):
    _active.reset(token)


# ---------- One private database per visitor ----------

VISITOR_ID = re.compile(r"^[A-Za-z0-9_-]{16,64}$")


class VisitorStore:
    """Keeps one small database file per visitor, with sample data, and deletes old ones."""

    def __init__(self, directory=None, max_age_hours=6, max_visitors=300, clock=time.time):
        self.directory = Path(directory) if directory else Path(tempfile.gettempdir()) / "pyjarvis-demo"
        self.directory.mkdir(parents=True, exist_ok=True)
        self.max_age = max_age_hours * 3600
        self.max_visitors = max_visitors
        self.clock = clock
        self._lock = threading.Lock()

    @staticmethod
    def new_id():
        return secrets.token_urlsafe(16)

    @staticmethod
    def is_valid_id(visitor_id):
        return isinstance(visitor_id, str) and VISITOR_ID.match(visitor_id) is not None

    def path_for(self, visitor_id):
        if not self.is_valid_id(visitor_id):
            raise ValueError("Not a valid visitor id")
        return self.directory / f"{visitor_id}.db"

    def files(self):
        return list(self.directory.glob("*.db"))

    def ensure(self, visitor_id):
        """Returns this visitor's database file, creating it with sample data the first time."""
        path = self.path_for(visitor_id)
        with self._lock:
            if path.exists():
                moment = self.clock()
                os.utime(path, (moment, moment))      # being used keeps it alive
                return path
            self._cleanup()
            with db.use_database(path):
                seed()
            moment = self.clock()
            os.utime(path, (moment, moment))          # age is counted from now, by this store's clock
        return path

    def cleanup(self):
        with self._lock:
            self._cleanup()

    def _cleanup(self):
        def modified(path):
            try:
                return path.stat().st_mtime
            except OSError:
                return 0

        files = sorted(self.files(), key=modified)
        cutoff = self.clock() - self.max_age
        expired = [f for f in files if modified(f) < cutoff]
        survivors = [f for f in files if f not in expired]
        too_many = max(0, len(survivors) - (self.max_visitors - 1))   # leave room for the new visitor
        for path in expired + survivors[:too_many]:
            for leftover in (path, path.with_name(path.name + "-journal")):
                try:
                    leftover.unlink()
                except FileNotFoundError:
                    pass
