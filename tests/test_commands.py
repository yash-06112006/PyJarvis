"""Tests for the command engine: matching phrases, priorities and error handling."""
import pytest

from jarvis import commands, settings
from jarvis import database as db
from jarvis.commands import command, run_command
from jarvis.speech import MicrophoneError

# ---------- Finding the right skill ----------

def test_time_and_date_skills(ask):
    matched, replies = ask("what time is it")
    assert matched and replies[0].startswith("The current time is")
    matched, replies = ask("what is the date today")
    assert matched and replies[0].startswith("Today's date is")


def test_matching_ignores_capital_letters(ask):
    assert ask("WHO ARE YOU")[0] is True


def test_who_are_you_uses_the_assistant_name(ask):
    assert "Jarvis" in ask("who are you")[1][0]
    settings.set_value("assistant_name", "Friday")
    assert "Friday" in ask("who are you")[1][0]


def test_text_with_no_matching_skill_returns_false(ask):
    matched, replies = ask("tell me about black holes")
    assert matched is False
    assert replies == []


@pytest.mark.parametrize("text", [
    "sometimes I forget things",     # contains "time" inside another word
    "please update the document",    # contains "date" inside another word
    "what is a timer",               # "timer" is not "time"
])
def test_phrases_only_match_whole_words(ask, text):
    assert ask(text)[0] is False


# ---------- Priority: notes win over everything else ----------

@pytest.mark.parametrize("text, saved", [
    ("add note open whatsapp for mom", "open whatsapp for mom"),
    ("add note update the resume", "update the resume"),
    ("add note remind me later", "remind me later"),
    ("add note what time is the meeting", "what time is the meeting"),
])
def test_a_note_can_contain_words_of_other_skills(ask, text, saved):
    matched, replies = ask(text)
    assert matched is True
    assert "Saved note" in replies[0]
    assert db.get_notes()[0]["text"] == saved


def test_first_registered_skill_wins_when_two_match(ask, temporary_commands):
    @command("zebra crossing")
    def first(text):
        from jarvis.speech import speak
        speak("first")

    @command("zebra crossing")
    def second(text):
        from jarvis.speech import speak
        speak("second")

    assert ask("zebra crossing")[1] == ["first"]


def test_priority_skills_run_before_normal_ones(ask, temporary_commands):
    from jarvis.speech import speak

    @command("zebra crossing")
    def normal(text):
        speak("normal")

    @command("zebra crossing", priority=True)
    def important(text):
        speak("important")

    assert ask("zebra crossing")[1] == ["important"]


# ---------- Skills that only work on the desktop ----------

@pytest.mark.parametrize("text", [
    "open whatsapp", "open angry birds", "open notepad", "open chrome", "open calculator",
    "open youtube", "open google", "take a screenshot", "stop talking", "open chat",
])
def test_desktop_only_skills_are_refused_on_the_web(ask, text):
    matched, replies = ask(text)
    assert matched is True
    assert replies == ["That command only works in the desktop app."]


def test_every_app_has_a_spoken_name_that_finds_it():
    for name, (aliases, _launcher) in commands.APPS.items():
        assert aliases, f"{name} has no spoken names"


# ---------- When a skill breaks ----------

def test_a_crashing_skill_gives_a_friendly_message(ask, temporary_commands):
    @command("explode now", priority=True)
    def explode(text):
        raise RuntimeError("kaboom")

    matched, replies = ask("please explode now")
    assert matched is True
    assert replies == ["Sorry, something went wrong with that command. The details are in the log file."]


def test_a_crash_is_written_to_the_log(ask, temporary_commands, caplog):
    @command("explode now", priority=True)
    def explode(text):
        raise RuntimeError("kaboom")

    ask("explode now")
    assert "Skill explode failed" in caplog.text
    assert "kaboom" in caplog.text


def test_a_skill_that_needs_the_microphone_says_so(ask, temporary_commands):
    @command("need mic", priority=True)
    def needs_mic(text):
        raise MicrophoneError("no device")

    assert ask("need mic")[1] == ["I can't use the microphone right now."]


def test_the_engine_keeps_working_after_a_crash(ask, temporary_commands):
    @command("explode now", priority=True)
    def explode(text):
        raise RuntimeError("kaboom")

    ask("explode now")
    assert "The current time is" in ask("what time is it")[1][0]


# ---------- Conversation memory skill ----------

def test_forget_the_conversation(ask):
    db.add_chat_message("user", "hello")
    db.add_chat_message("assistant", "hi")
    assert ask("forget our conversation")[1] == ["Okay, I have cleared our conversation."]
    assert db.get_recent_chat() == []
    assert ask("clear chat history")[1] == ["There was nothing to clear."]


# ---------- The decorator itself ----------

def test_command_marks_skills_as_desktop_only_only_when_asked(temporary_commands):
    @command("alpha phrase")
    def normal(text):
        pass

    @command("beta phrase", local_only=True)
    def desktop(text):
        pass

    assert normal.local_only is False
    assert desktop.local_only is True


def test_command_returns_the_function_unchanged(temporary_commands):
    def original(text):
        return "result"

    assert command("gamma phrase")(original) is original
