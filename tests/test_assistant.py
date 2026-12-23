"""Tests for the voice loop: passcode, wake word, quitting, and surviving errors."""
import pytest

from jarvis import app_control, assistant, settings
from jarvis.speech import MicrophoneError

PASSCODE = "2005"


class Heard:
    """A pretend microphone: gives the listed answers one by one, or raises the listed errors."""

    def __init__(self, *items):
        self.items = list(items)
        self.calls = 0

    def __call__(self):
        self.calls += 1
        item = self.items.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def voice(monkeypatch):
    """Everything the voice loop talks to, replaced by simple fakes."""
    said, asked_ai, commands_run = [], [], []
    monkeypatch.setattr(assistant, "speak", said.append)
    monkeypatch.setattr(assistant, "PASSCODE", PASSCODE)
    monkeypatch.setattr(assistant, "playsound", lambda path: None)
    monkeypatch.setattr(assistant, "STARTUP_SOUND", "/no/such/sound.mp3")
    monkeypatch.setattr(assistant.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(assistant, "chat_with_groq", lambda text: asked_ai.append(text) or "AI answer")
    monkeypatch.setattr(assistant, "run_command", lambda text: commands_run.append(text) or text.startswith("skill"))
    app_control.quit_event.clear()
    yield type("Voice", (), {"said": said, "ai": asked_ai, "commands": commands_run})
    app_control.quit_event.clear()


def run(monkeypatch, *heard):
    monkeypatch.setattr(assistant, "listen", Heard(*heard))
    assistant.run_jarvis()


# ---------- The passcode ----------

def test_correct_passcode(monkeypatch, voice):
    monkeypatch.setattr(assistant, "listen", Heard(PASSCODE))
    assert assistant.authenticate_passcode() is True
    assert "Access granted. Welcome back." in voice.said


def test_passcode_with_spaces_is_accepted(monkeypatch, voice):
    monkeypatch.setattr(assistant, "listen", Heard("20 05"))
    assert assistant.authenticate_passcode() is True


def test_three_wrong_attempts_switch_voice_mode_off(monkeypatch, voice):
    listener = Heard("1234", "9999", "")
    monkeypatch.setattr(assistant, "listen", listener)
    assert assistant.authenticate_passcode() is False
    assert listener.calls == 3
    assert voice.said[-1] == "Voice mode is off. You can still type commands in the chat window."


def test_the_second_try_can_succeed(monkeypatch, voice):
    listener = Heard("wrong", PASSCODE)
    monkeypatch.setattr(assistant, "listen", listener)
    assert assistant.authenticate_passcode() is True
    assert listener.calls == 2


def test_no_passcode_set_means_nobody_gets_in(monkeypatch, voice):
    monkeypatch.setattr(assistant, "PASSCODE", None)
    monkeypatch.setattr(assistant, "listen", Heard("", "", ""))
    assert assistant.authenticate_passcode() is False


# ---------- The wake word ----------

def test_sentences_without_the_wake_word_are_ignored(monkeypatch, voice):
    run(monkeypatch, PASSCODE, "what is the weather", "tell me a joke", "jarvis stop")
    assert voice.ai == []
    assert voice.commands == []


def test_the_wake_word_is_removed_before_the_command_runs(monkeypatch, voice):
    run(monkeypatch, PASSCODE, "jarvis skill what time is it", "jarvis stop")
    assert voice.commands[0] == "skill what time is it"


def test_unknown_commands_go_to_the_ai(monkeypatch, voice):
    run(monkeypatch, PASSCODE, "jarvis explain gravity", "jarvis stop")
    assert voice.ai == ["explain gravity"]
    assert "AI answer" in voice.said


def test_known_commands_do_not_go_to_the_ai(monkeypatch, voice):
    run(monkeypatch, PASSCODE, "jarvis skill open notes", "jarvis stop")
    assert voice.ai == []


def test_only_the_wake_word_does_nothing(monkeypatch, voice):
    run(monkeypatch, PASSCODE, "jarvis", "jarvis stop")
    assert voice.ai == []


def test_the_wake_word_can_be_changed_in_settings(monkeypatch, voice):
    settings.set_value("wake_word", "friday")
    run(monkeypatch, PASSCODE, "jarvis explain gravity", "friday explain tides", "friday stop")
    assert voice.ai == ["explain tides"]


# ---------- Quitting ----------

@pytest.mark.parametrize("phrase", [
    "stop", "stop jarvis", "close", "close jarvis", "quit", "bye",
    "exit", "exit now", "shutdown", "shutdown please", "goodbye", "goodbye everyone",
])
def test_quit_phrases_close_the_app(monkeypatch, voice, phrase):
    run(monkeypatch, PASSCODE, f"jarvis {phrase}")
    assert "Shutting down. Goodbye!" in voice.said
    assert app_control.quit_event.is_set()


@pytest.mark.parametrize("phrase", [
    "close the door", "stop talking", "quit smoking", "what does bye mean", "add note stop at the shop",
])
def test_sentences_that_only_contain_a_quit_word_do_not_close_the_app(monkeypatch, voice, phrase):
    run(monkeypatch, PASSCODE, f"jarvis {phrase}", "jarvis stop")
    assert voice.said.count("Shutting down. Goodbye!") == 1      # only the final "stop" closed it
    assert voice.commands[0] == phrase       # it was treated as an ordinary sentence


# ---------- Surviving errors ----------

def test_a_temporary_error_does_not_end_voice_mode(monkeypatch, voice):
    run(monkeypatch, PASSCODE, ValueError("glitch"), ValueError("glitch"), "jarvis explain gravity", "jarvis stop")
    assert voice.said.count("Sorry, something went wrong. I am still listening.") == 2
    assert voice.ai == ["explain gravity"]
    assert app_control.quit_event.is_set()


def test_the_error_counter_resets_after_a_good_round(monkeypatch, voice):
    errors = [ValueError("e")] * (assistant.MAX_FAILURES - 1)
    run(monkeypatch, PASSCODE, *errors, "jarvis explain a", *errors, "jarvis stop")
    assert not any("turning it off" in line for line in voice.said)


def test_many_errors_in_a_row_switch_voice_mode_off(monkeypatch, voice):
    run(monkeypatch, PASSCODE, *[ValueError("e")] * assistant.MAX_FAILURES)
    assert "Voice mode keeps failing, so I am turning it off. You can still type commands." in voice.said
    assert not app_control.quit_event.is_set()          # the chat window stays open


def test_errors_are_written_to_the_log(monkeypatch, voice, caplog):
    run(monkeypatch, PASSCODE, ValueError("glitch"), "jarvis stop")
    assert "Error in the voice loop (1 in a row)" in caplog.text


def test_missing_microphone_at_the_start(monkeypatch, voice):
    run(monkeypatch, MicrophoneError("No Default Input Device Available"))
    assert voice.said[-1].startswith("I can't use the microphone, so voice mode is off.")


def test_microphone_lost_later_stops_voice_mode_cleanly(monkeypatch, voice):
    run(monkeypatch, PASSCODE, MicrophoneError("device lost"))
    assert voice.said[-1].startswith("I can't use the microphone, so voice mode is off.")
    assert not app_control.quit_event.is_set()


def test_an_unexpected_crash_only_stops_voice_mode(monkeypatch, voice):
    monkeypatch.setattr(assistant, "authenticate_passcode", lambda: 1 / 0)
    assistant.run_jarvis()
    assert voice.said[-1] == "Voice mode stopped because of an error. You can still type commands in the chat window."
