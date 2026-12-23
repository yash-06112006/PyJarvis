"""Tests for the skills that control the computer: opening apps, web searches, screenshots.
Nothing is really opened: the computer's functions are replaced by recorders."""
import sys

import pytest

from jarvis import commands, speech


@pytest.fixture
def desktop(monkeypatch):
    """Replaces everything the desktop skills touch, and records what they did."""
    done = type("Done", (), {})()
    done.said, done.opened_pages, done.programs, done.shell, done.heard = [], [], [], [], []
    monkeypatch.setattr(commands, "speak", done.said.append)
    monkeypatch.setattr(commands.webbrowser, "open", done.opened_pages.append)
    monkeypatch.setattr(commands.subprocess, "Popen", lambda path: done.programs.append(path))
    monkeypatch.setattr(commands.os, "system", done.shell.append)
    monkeypatch.setattr(commands, "listen", lambda: done.heard.pop(0) if done.heard else "")
    return done


# ---------- Opening apps ----------

def test_whatsapp_is_opened_through_the_windows_app_folder(desktop):
    assert commands.run_command("open whatsapp") is True
    assert desktop.shell == ["start shell:AppsFolder\\5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App"]
    assert desktop.said == ["Opening WhatsApp"]


@pytest.mark.parametrize("phrase", ["whats app", "angry birds"])   # how speech recognition sometimes hears it
def test_whatsapp_is_found_by_its_misheard_names_too(desktop, phrase):
    commands.run_command(f"open {phrase}")
    assert desktop.said == ["Opening WhatsApp"]


@pytest.mark.parametrize("text, program, spoken", [
    ("open chrome", r"C:\Program Files\Google\Chrome\Application\chrome.exe", "Opening Chrome"),
    ("open notepad", "notepad.exe", "Opening Notepad"),
    ("open note pad", "notepad.exe", "Opening Notepad"),
    ("open calculator", "calc.exe", "Opening Calculator"),
    ("open file explorer", "explorer.exe", "Opening File Explorer"),
    ("open command prompt", "cmd.exe", "Opening Command Prompt"),
])
def test_programs_are_started(desktop, text, program, spoken):
    commands.run_command(text)
    assert desktop.programs == [program]
    assert desktop.said == [spoken]


def test_an_app_that_cannot_start_gives_an_apology_and_a_log_entry(desktop, monkeypatch, caplog):
    def broken(path):
        raise FileNotFoundError(path)

    monkeypatch.setattr(commands.subprocess, "Popen", broken)
    assert commands.run_command("open notepad") is True
    assert desktop.said == ["Sorry, I couldn't open Notepad."]
    assert "Could not open Notepad" in caplog.text


def test_each_app_skill_has_its_own_name_in_the_log():
    names = {func.__name__ for _phrases, func in commands.COMMANDS}
    assert {"open_whatsapp", "open_chrome", "open_notepad", "open_file_explorer", "open_command_prompt"} <= names


# ---------- YouTube and Google ----------

def test_youtube_search(desktop):
    desktop.heard.append("lofi music")
    commands.run_command("open youtube")
    assert desktop.opened_pages == ["https://www.youtube.com/results?search_query=lofi+music"]
    assert desktop.said == ["What do you want to watch on YouTube?", "Searching YouTube for lofi music"]


def test_youtube_without_a_search_opens_the_home_page(desktop):
    commands.run_command("open youtube")
    assert desktop.opened_pages == ["https://www.youtube.com"]
    assert desktop.said[-1] == "Opening YouTube"


def test_google_search(desktop):
    desktop.heard.append("python tutorials")
    commands.run_command("search google")
    assert desktop.opened_pages == ["https://www.google.com/search?q=python+tutorials"]
    assert desktop.said[-1] == "Searching Google for python tutorials"


def test_google_with_wikipedia_opens_the_wikipedia_page(desktop):
    desktop.heard.append("black holes wikipedia")
    commands.run_command("search google")
    assert desktop.opened_pages == ["https://en.wikipedia.org/wiki/black_holes"]
    assert desktop.said[-1] == "Opening Wikipedia page for black holes"


def test_google_without_a_search_opens_the_home_page(desktop):
    commands.run_command("search google")
    assert desktop.opened_pages == ["https://www.google.com"]


# ---------- Screenshot ----------

def test_screenshot_is_saved_in_the_screenshots_folder(desktop, monkeypatch, tmp_path):
    taken = []
    monkeypatch.setitem(sys.modules, "pyautogui", type("FakePyAutoGui", (), {"screenshot": staticmethod(taken.append)}))
    monkeypatch.setattr(commands, "SCREENSHOT_DIR", tmp_path / "shots")
    commands.run_command("take a screenshot")
    assert (tmp_path / "shots").is_dir()
    assert len(taken) == 1 and taken[0].startswith(str(tmp_path / "shots")) and taken[0].endswith(".png")
    assert desktop.said[0].startswith("Screenshot taken and saved as")


# ---------- Stopping the voice ----------

def test_stop_talking_stops_the_voice(desktop):
    before = speech._stop_counter
    commands.run_command("be quiet")
    assert speech._stop_counter == before + 1


def test_open_chat_says_the_window_is_already_open(desktop):
    commands.run_command("open chat")
    assert desktop.said == ["The chat window is already open."]
