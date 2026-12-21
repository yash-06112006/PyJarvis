"""Skills for notes and to-dos, saved in the SQLite database."""
import re

from jarvis import database as db
from jarvis.commands import command
from jarvis.speech import is_capturing, listen, speak

MAX_READ = 10  # read at most this many items aloud

NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}

ADD_NOTE = ["add a note", "add note", "take a note", "take note", "make a note", "note down", "new note"]
DELETE_NOTE = ["delete note", "remove note"]
SHOW_NOTES = ["show my notes", "show notes", "read my notes", "read notes", "list notes",
              "what are my notes", "my notes"]

ADD_TODO = ["add a todo", "add todo", "add a to-do", "add to-do", "add a to do", "add to do",
            "add a task", "add task", "new task", "new todo"]
COMPLETE_TODO = ["complete todo", "complete to-do", "complete to do", "complete task",
                 "finish todo", "finish task", "mark todo", "mark to-do", "mark to do", "mark task"]
DELETE_TODO = ["delete todo", "delete to-do", "delete to do", "delete task", "remove todo", "remove task"]
SHOW_TODOS = ["show my todos", "show my todo", "show todos", "show my to-do", "show my to do",
              "my todo list", "my to-do list", "my to do list", "show my tasks", "show tasks",
              "what are my tasks", "what do i have to do", "my tasks"]


# ---------- Helpers ----------

def _text_after(text, phrases):
    """Return what comes after the first trigger phrase found in text."""
    for phrase in phrases:
        match = re.search(rf"\b{re.escape(phrase)}\b\s*(.*)", text, re.IGNORECASE)
        if match:
            rest = match.group(1).strip()
            return re.sub(r"^(that|to|about)\s+", "", rest, flags=re.IGNORECASE)
    return ""


def _find_number(text):
    match = re.search(r"\d+", text)
    if match:
        return int(match.group())
    for word in text.lower().split():
        if word in NUMBER_WORDS:
            return NUMBER_WORDS[word]
    return None


def _count(number, word):
    """1 note, 2 notes."""
    return f"{number} {word}" if number == 1 else f"{number} {word}s"


def _ask(question, example):
    """Ask by voice. In the web dashboard there is no microphone, so ask for one full message."""
    if is_capturing():
        speak(f"Please put it all in one message, for example: {example}")
        return ""
    speak(question)
    return listen()


def _read_aloud(intro, lines):
    spoken = " ".join(lines[:MAX_READ])
    if len(lines) > MAX_READ:
        spoken += f" And {len(lines) - MAX_READ} more."
    speak(f"{intro} {spoken}")


# ---------- Notes ----------

@command(*ADD_NOTE, priority=True)
def add_note(text):
    note = _text_after(text, ADD_NOTE)
    if not note:
        note = _ask("What should I note down?", "add note buy milk")
    if note:
        note_id = db.add_note(note)
        speak(f"Saved note {note_id}: {note}")
    elif not is_capturing():
        speak("I didn't catch the note. Please try again.")


@command(*DELETE_NOTE, priority=True)
def delete_note(text):
    number = _find_number(text)
    if number is None:
        speak("Which note? For example, say delete note 2.")
    elif db.delete_note(number):
        speak(f"Deleted note {number}.")
    else:
        speak(f"I couldn't find note {number}.")


@command(*SHOW_NOTES, priority=True)
def show_notes(text):
    notes = db.get_notes()
    if not notes:
        speak("You have no notes.")
        return
    lines = [f"Note {n['id']}: {n['text']}." for n in notes]
    _read_aloud(f"You have {_count(len(notes), 'note')}.", lines)


# ---------- To-dos ----------

@command(*ADD_TODO, priority=True)
def add_todo(text):
    task = _text_after(text, ADD_TODO)
    if not task:
        task = _ask("What is the task?", "add todo finish report")
    if task:
        todo_id = db.add_todo(task)
        speak(f"Added task {todo_id}: {task}")
    elif not is_capturing():
        speak("I didn't catch the task. Please try again.")


@command(*COMPLETE_TODO, priority=True)
def complete_todo(text):
    number = _find_number(text)
    if number is None:
        speak("Which task? For example, say complete task 2.")
    elif db.complete_todo(number):
        speak(f"Marked task {number} as done.")
    else:
        speak(f"I couldn't find task {number}.")


@command(*DELETE_TODO, priority=True)
def delete_todo(text):
    number = _find_number(text)
    if number is None:
        speak("Which task? For example, say delete task 2.")
    elif db.delete_todo(number):
        speak(f"Deleted task {number}.")
    else:
        speak(f"I couldn't find task {number}.")


@command(*SHOW_TODOS, priority=True)
def show_todos(text):
    todos = db.get_todos()
    if not todos:
        speak("You have no pending tasks.")
        return
    lines = [f"Task {t['id']}: {t['task']}." for t in todos]
    _read_aloud(f"You have {_count(len(todos), 'pending task')}.", lines)