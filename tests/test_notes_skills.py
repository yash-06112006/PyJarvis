"""Tests for the notes and to-do skills, driven by typed text."""
import pytest

from jarvis import database as db
from jarvis import notes_skills


# ---------- Small helpers ----------

@pytest.mark.parametrize("text, phrases, expected", [
    ("add note buy milk", notes_skills.ADD_NOTE, "buy milk"),
    ("take a note that I have a viva", notes_skills.ADD_NOTE, "I have a viva"),
    ("add a note about the project", notes_skills.ADD_NOTE, "the project"),
    ("note down call mom", notes_skills.ADD_NOTE, "call mom"),
    ("Add Note Buy MILK", notes_skills.ADD_NOTE, "Buy MILK"),
    ("add note", notes_skills.ADD_NOTE, ""),
    ("hello there", notes_skills.ADD_NOTE, ""),
    ("add todo to finish the report", notes_skills.ADD_TODO, "finish the report"),
])
def test_text_after_the_trigger_phrase(text, phrases, expected):
    assert notes_skills._text_after(text, phrases) == expected


@pytest.mark.parametrize("text, expected", [
    ("delete note 12", 12), ("delete note two", 2), ("delete note ten", 10),
    ("delete note", None), ("delete note 3 and 4", 3),
])
def test_find_number(text, expected):
    assert notes_skills._find_number(text) == expected


@pytest.mark.parametrize("number, word, expected", [
    (1, "note", "1 note"), (2, "note", "2 notes"), (0, "note", "0 notes"),
    (1, "pending task", "1 pending task"),
])
def test_count_uses_the_right_plural(number, word, expected):
    assert notes_skills._count(number, word) == expected


# ---------- Adding notes ----------

@pytest.mark.parametrize("text, saved", [
    ("add note buy milk", "buy milk"),
    ("take a note that I have a viva on Monday", "I have a viva on Monday"),
    ("note down call mom", "call mom"),
    ("Add Note Buy MILK", "Buy MILK"),
])
def test_add_note(ask, text, saved):
    matched, replies = ask(text)
    assert matched
    assert replies == [f"Saved note 1: {saved}"]
    assert [n["text"] for n in db.get_notes()] == [saved]


def test_add_note_without_text_on_the_web_asks_for_one_message(ask):
    matched, replies = ask("add note")
    assert matched
    assert "put it all in one message" in replies[0]
    assert db.get_notes() == []


def test_add_note_by_voice_asks_and_listens(monkeypatch):
    said = []
    monkeypatch.setattr(notes_skills, "speak", said.append)
    monkeypatch.setattr(notes_skills, "listen", lambda: "call the dentist")
    notes_skills.add_note("add note")
    assert said[0] == "What should I note down?"
    assert said[1] == "Saved note 1: call the dentist"


def test_add_note_by_voice_when_nothing_is_heard(monkeypatch):
    said = []
    monkeypatch.setattr(notes_skills, "speak", said.append)
    monkeypatch.setattr(notes_skills, "listen", lambda: "")
    notes_skills.add_note("add note")
    assert said[-1] == "I didn't catch the note. Please try again."
    assert db.get_notes() == []


# ---------- Showing and deleting notes ----------

def test_show_notes_when_there_are_none(ask):
    assert ask("show my notes")[1] == ["You have no notes."]


def test_show_notes_uses_singular_and_plural(ask):
    db.add_note("buy milk")
    assert ask("show my notes")[1] == ["You have 1 note. Note 1: buy milk."]
    db.add_note("call mom")
    reply = ask("show my notes")[1][0]
    assert reply.startswith("You have 2 notes.")
    assert "Note 2: call mom." in reply


def test_reading_a_long_list_stops_after_ten(ask):
    for number in range(12):
        db.add_note(f"note {number}")
    reply = ask("show my notes")[1][0]
    assert reply.startswith("You have 12 notes.")
    assert "Note 10:" in reply and "Note 11:" not in reply
    assert reply.endswith("And 2 more.")


def test_delete_note(ask):
    db.add_note("temporary")
    assert ask("delete note 1")[1] == ["Deleted note 1."]
    assert db.get_notes() == []


def test_delete_note_with_a_number_word(ask):
    db.add_note("temporary")
    assert ask("delete note one")[1] == ["Deleted note 1."]


def test_delete_missing_note(ask):
    assert ask("delete note 5")[1] == ["I couldn't find note 5."]


def test_delete_note_without_a_number(ask):
    assert ask("delete note")[1] == ["Which note? For example, say delete note 2."]


# ---------- To-dos ----------

@pytest.mark.parametrize("text, saved", [
    ("add todo finish report", "finish report"),
    ("add to do push to github", "push to github"),
    ("add to-do read chapter 3", "read chapter 3"),
    ("add a task call the bank", "call the bank"),
    ("new task water the plants", "water the plants"),
])
def test_add_todo(ask, text, saved):
    matched, replies = ask(text)
    assert matched
    assert replies == [f"Added task 1: {saved}"]
    assert [t["task"] for t in db.get_todos()] == [saved]


def test_add_todo_without_text_on_the_web(ask):
    assert "put it all in one message" in ask("add todo")[1][0]
    assert db.get_todos() == []


def test_show_tasks(ask):
    assert ask("show my tasks")[1] == ["You have no pending tasks."]
    db.add_todo("finish report")
    assert ask("what are my tasks")[1] == ["You have 1 pending task. Task 1: finish report."]
    db.add_todo("push code")
    assert ask("show my to-do list")[1][0].startswith("You have 2 pending tasks.")


@pytest.mark.parametrize("text", ["complete task 1", "mark task one as done", "finish task 1", "mark todo 1 done"])
def test_complete_task(ask, text):
    db.add_todo("finish report")
    assert ask(text)[1] == ["Marked task 1 as done."]
    assert db.get_todos() == []
    assert len(db.get_todos(include_done=True)) == 1


def test_completed_tasks_are_not_listed(ask):
    done = db.add_todo("old")
    db.add_todo("new")
    db.complete_todo(done)
    reply = ask("show my tasks")[1][0]
    assert "new" in reply and "old" not in reply


def test_delete_task(ask):
    db.add_todo("temporary")
    assert ask("delete task 1")[1] == ["Deleted task 1."]
    assert ask("delete task 1")[1] == ["I couldn't find task 1."]


def test_task_commands_without_a_number(ask):
    assert "Which task?" in ask("complete task")[1][0]
    assert "Which task?" in ask("delete task")[1][0]
