"""Tests for the SQLite layer: notes, to-dos, reminders and chat history."""
import threading
from datetime import timedelta

from jarvis import database as db


# ---------- Setup ----------

def test_init_db_can_run_twice_without_losing_data():
    db.add_note("keep me")
    db.init_db()
    db.init_db()
    assert [n["text"] for n in db.get_notes()] == ["keep me"]


def test_now_is_a_plain_datetime_without_timezone_info():
    assert db.now().tzinfo is None


# ---------- Notes ----------

def test_add_and_list_notes(clock):
    first = db.add_note("buy milk")
    second = db.add_note("call mom")
    assert (first, second) == (1, 2)
    notes = db.get_notes()
    assert [n["text"] for n in notes] == ["buy milk", "call mom"]
    assert notes[0]["created_at"] == "2026-12-21 14:30:00"


def test_delete_note():
    note_id = db.add_note("temporary")
    assert db.delete_note(note_id) is True
    assert db.get_notes() == []


def test_delete_missing_note_returns_false():
    assert db.delete_note(999) is False


def test_deleted_ids_are_not_reused():
    first = db.add_note("one")
    db.delete_note(first)
    assert db.add_note("two") > first


def test_notes_keep_special_characters():
    text = "it's 100% \"quoted\" <b>bold</b> ; DROP TABLE notes;--"
    db.add_note(text)
    assert db.get_notes()[0]["text"] == text   # parameters, not string-building, keep this safe


# ---------- To-dos ----------

def test_add_and_list_todos():
    db.add_todo("finish report")
    db.add_todo("push to github")
    assert [t["task"] for t in db.get_todos()] == ["finish report", "push to github"]


def test_completed_todos_are_hidden_unless_asked_for():
    todo_id = db.add_todo("finish report")
    db.add_todo("push to github")
    assert db.complete_todo(todo_id) is True
    assert [t["task"] for t in db.get_todos()] == ["push to github"]
    everything = db.get_todos(include_done=True)
    assert [(t["task"], t["done"]) for t in everything] == [("finish report", 1), ("push to github", 0)]


def test_complete_and_delete_missing_todo_return_false():
    assert db.complete_todo(999) is False
    assert db.delete_todo(999) is False


def test_delete_todo():
    todo_id = db.add_todo("temporary")
    assert db.delete_todo(todo_id) is True
    assert db.get_todos(include_done=True) == []


# ---------- Reminders ----------

def test_pending_reminders_are_sorted_by_time(clock):
    db.add_reminder("later", clock() + timedelta(hours=2))
    db.add_reminder("sooner", clock() + timedelta(minutes=5))
    assert [r["message"] for r in db.get_pending_reminders()] == ["sooner", "later"]


def test_only_reminders_whose_time_has_come_are_due(clock):
    db.add_reminder("past", clock() - timedelta(minutes=1))
    db.add_reminder("future", clock() + timedelta(minutes=1))
    assert [r["message"] for r in db.get_due_reminders()] == ["past"]


def test_a_reminder_exactly_now_is_due(clock):
    db.add_reminder("right now", clock())
    assert len(db.get_due_reminders()) == 1


def test_reminder_becomes_due_when_the_clock_moves_on(clock):
    db.add_reminder("soon", clock() + timedelta(minutes=10))
    assert db.get_due_reminders() == []
    clock.advance(minutes=10)
    assert [r["message"] for r in db.get_due_reminders()] == ["soon"]


def test_finished_reminder_is_no_longer_pending_or_due(clock):
    reminder_id = db.add_reminder("done soon", clock() - timedelta(minutes=1))
    assert db.mark_reminder_done(reminder_id) is True
    assert db.get_due_reminders() == []
    assert db.get_pending_reminders() == []


def test_delete_reminder(clock):
    reminder_id = db.add_reminder("temporary", clock() + timedelta(hours=1))
    assert db.delete_reminder(reminder_id) is True
    assert db.delete_reminder(reminder_id) is False
    assert db.mark_reminder_done(reminder_id) is False


def test_reminder_time_is_stored_as_text_in_a_fixed_format(clock):
    db.add_reminder("check format", clock() + timedelta(hours=1))
    assert db.get_pending_reminders()[0]["remind_at"] == "2026-12-21 15:30:00"


# ---------- Chat history (conversation memory) ----------

def test_recent_chat_is_oldest_first_and_limited():
    for number in range(6):
        db.add_chat_message("user" if number % 2 == 0 else "assistant", f"message {number}")
    recent = db.get_recent_chat(limit=3)
    assert [m["content"] for m in recent] == ["message 3", "message 4", "message 5"]
    assert [m["role"] for m in recent] == ["assistant", "user", "assistant"]


def test_recent_chat_has_only_role_and_content():
    db.add_chat_message("user", "hello")
    assert db.get_recent_chat() == [{"role": "user", "content": "hello"}]


def test_clear_chat_history_returns_how_many_were_removed():
    db.add_chat_message("user", "a")
    db.add_chat_message("assistant", "b")
    assert db.clear_chat_history() == 2
    assert db.clear_chat_history() == 0
    assert db.get_recent_chat() == []


def test_old_chat_messages_are_deleted_to_keep_the_table_small(monkeypatch):
    monkeypatch.setattr(db, "KEEP_MESSAGES", 5)
    for number in range(8):
        db.add_chat_message("user", f"m{number}")
    kept = [m["content"] for m in db.get_recent_chat(limit=100)]
    assert kept == ["m3", "m4", "m5", "m6", "m7"]


# ---------- Several threads at once (the voice thread, reminder thread and website) ----------

def test_many_threads_can_write_at_the_same_time():
    def add_ten(prefix):
        for number in range(10):
            db.add_note(f"{prefix}-{number}")

    threads = [threading.Thread(target=add_ten, args=(f"t{i}",)) for i in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(db.get_notes()) == 80