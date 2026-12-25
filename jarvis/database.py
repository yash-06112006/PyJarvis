"""Database: SQLite storage for notes, to-dos and reminders.

Every function opens its own short connection, so it is safe to call from
the voice thread, the reminder thread and later from the Flask website.
"""
import contextvars
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import pytz

from jarvis.config import BASE_DIR, TIMEZONE

# Set the PYJARVIS_DB environment variable to use a different database file,
# for example a demo database for screenshots, so your real notes stay private.
_custom_db = os.environ.get("PYJARVIS_DB")
DB_PATH = (BASE_DIR / _custom_db) if _custom_db else (BASE_DIR / "pyjarvis.db")  # an absolute path stays as it is
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"

# The website demo gives every visitor a database of their own. While a request is handled,
# this holds that visitor's file; when it is empty, DB_PATH is used.
_db_override = contextvars.ContextVar("pyjarvis_db_path", default=None)


def set_database(path):
    """Use another database file in the current request or thread. Returns a token for reset_database."""
    return _db_override.set(Path(path))


def reset_database(token):
    _db_override.reset(token)


@contextmanager
def use_database(path):
    """with use_database(path): ...  runs everything inside the block against another database file."""
    token = set_database(path)
    try:
        yield
    finally:
        reset_database(token)


def now():
    """Current time in the configured timezone, as a plain datetime."""
    return datetime.now(pytz.timezone(TIMEZONE)).replace(tzinfo=None)


@contextmanager
def connect():
    conn = sqlite3.connect(_db_override.get() or DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    """Create the tables if they do not exist yet."""
    with connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task TEXT NOT NULL,
                done INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message TEXT NOT NULL,
                remind_at TEXT NOT NULL,
                done INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS chat_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )


# ---------- Notes ----------

def add_note(text):
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO notes (text, created_at) VALUES (?, ?)",
            (text, now().strftime(TIME_FORMAT)),
        )
        return cur.lastrowid


def get_notes():
    with connect() as conn:
        rows = conn.execute("SELECT * FROM notes ORDER BY id").fetchall()
        return [dict(row) for row in rows]


def delete_note(note_id):
    with connect() as conn:
        cur = conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        return cur.rowcount > 0


# ---------- To-dos ----------

def add_todo(task):
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO todos (task, created_at) VALUES (?, ?)",
            (task, now().strftime(TIME_FORMAT)),
        )
        return cur.lastrowid


def get_todos(include_done=False):
    query = "SELECT * FROM todos" if include_done else "SELECT * FROM todos WHERE done = 0"
    with connect() as conn:
        rows = conn.execute(query + " ORDER BY id").fetchall()
        return [dict(row) for row in rows]


def complete_todo(todo_id):
    with connect() as conn:
        cur = conn.execute("UPDATE todos SET done = 1 WHERE id = ?", (todo_id,))
        return cur.rowcount > 0


def delete_todo(todo_id):
    with connect() as conn:
        cur = conn.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
        return cur.rowcount > 0


# ---------- Reminders ----------

def add_reminder(message, remind_at):
    """remind_at is a datetime object."""
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO reminders (message, remind_at) VALUES (?, ?)",
            (message, remind_at.strftime(TIME_FORMAT)),
        )
        return cur.lastrowid


def get_pending_reminders():
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM reminders WHERE done = 0 ORDER BY remind_at"
        ).fetchall()
        return [dict(row) for row in rows]


def get_due_reminders():
    """Reminders that are not done and whose time has arrived."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM reminders WHERE done = 0 AND remind_at <= ? ORDER BY remind_at",
            (now().strftime(TIME_FORMAT),),
        ).fetchall()
        return [dict(row) for row in rows]


def mark_reminder_done(reminder_id):
    with connect() as conn:
        cur = conn.execute("UPDATE reminders SET done = 1 WHERE id = ?", (reminder_id,))
        return cur.rowcount > 0


def delete_reminder(reminder_id):
    with connect() as conn:
        cur = conn.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
        return cur.rowcount > 0

    

# ---------- Chat history (conversation memory) ----------

KEEP_MESSAGES = 200  # older messages are deleted so the table never grows forever


def add_chat_message(role, content):
    """role is "user" or "assistant"."""
    with connect() as conn:
        conn.execute(
            "INSERT INTO chat_history (role, content, created_at) VALUES (?, ?, ?)",
            (role, content, now().strftime(TIME_FORMAT)),
        )
        conn.execute(
            "DELETE FROM chat_history WHERE id NOT IN "
            "(SELECT id FROM chat_history ORDER BY id DESC LIMIT ?)",
            (KEEP_MESSAGES,),
        )


def get_recent_chat(limit=10):
    """The last few messages, oldest first, ready to send to the AI."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT role, content FROM chat_history ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [{"role": row["role"], "content": row["content"]} for row in reversed(rows)]


def clear_chat_history():
    """Delete the whole conversation. Returns how many messages were removed."""
    with connect() as conn:
        return conn.execute("DELETE FROM chat_history").rowcount