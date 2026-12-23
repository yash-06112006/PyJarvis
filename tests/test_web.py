"""Tests for the website: pages, forms, security token, JSON endpoints and helper functions."""
import re
import threading
from datetime import datetime, timedelta

import pytest
import requests

from jarvis import database as db
from jarvis import settings, web
from jarvis.web import create_app, friendly_time, greeting, parse_when, time_until
from tests.fakes import FORECAST, GEO_JAIPUR, FakeResponse, rss


class Browser:
    """A pretend browser: keeps the session cookie and sends the security token for you."""

    def __init__(self, client):
        self.client = client
        self.token = re.search(r'name="csrf-token" content="([0-9a-f]+)"', self.html("/")).group(1)

    def html(self, url):
        return self.client.get(url).get_data(as_text=True)

    def post(self, url, **data):
        """Submit a form with the token, follow the redirect, and return the page that comes back."""
        response = self.client.post(url, data={"csrf_token": self.token, **data}, follow_redirects=True)
        return response.get_data(as_text=True)

    def chat(self, message):
        response = self.client.post("/api/chat", json={"message": message}, headers={"X-CSRF-Token": self.token})
        return response.status_code, response.get_json()


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def browser(app):
    return Browser(app.test_client())


# ---------- Pages ----------

@pytest.mark.parametrize("url", ["/", "/chat", "/notes", "/todos", "/reminders", "/settings"])
def test_every_page_loads(browser, url):
    assert browser.client.get(url).status_code == 200


@pytest.mark.parametrize("url", ["/static/style.css", "/static/app.js", "/static/home.js", "/static/chat.js", "/static/voice.js"])
def test_static_files_are_served(browser, url):
    assert browser.client.get(url).status_code == 200


def test_unknown_page_shows_a_friendly_404(browser):
    response = browser.client.get("/nothing-here")
    assert response.status_code == 404
    assert "Page not found" in response.get_data(as_text=True)


def test_every_page_has_the_navigation_bar(browser):
    page = browser.html("/")
    for label in ["Home", "Chat", "Notes", "To-dos", "Reminders", "Settings", "navbar-toggler"]:
        assert label in page


def test_the_current_page_is_highlighted_in_the_navigation(browser):
    page = browser.html("/notes")
    assert re.search(r'class="nav-link active"\s+href="/notes"', page)


def test_the_assistant_name_appears_on_every_page(browser):
    settings.set_value("assistant_name", "Friday")
    assert "Friday" in browser.html("/")
    assert "Friday" in browser.html("/notes")


def test_the_chat_page_has_everything_the_scripts_need(browser):
    page = browser.html("/chat")
    ids = re.findall(r'id="([^"]+)"', page)
    for needed in ["chat-form", "chat-input", "chat-log", "mic-button", "read-aloud", "stop-speaking", "voice-status"]:
        assert needed in ids
    assert len(ids) == len(set(ids))                                     # no id is used twice
    assert page.index("app.js") < page.index("voice.js") < page.index("chat.js")


# ---------- The security token ----------

def test_a_form_without_the_token_is_refused(browser):
    response = browser.client.post("/notes", data={"text": "sneaky"})
    assert response.status_code == 400
    assert "session expired" in response.get_data(as_text=True)
    assert db.get_notes() == []


def test_a_form_with_a_wrong_token_is_refused(browser):
    response = browser.client.post("/notes", data={"csrf_token": "0" * 32, "text": "sneaky"})
    assert response.status_code == 400
    assert db.get_notes() == []


def test_a_token_from_another_browser_does_not_work(app, browser):
    stranger = app.test_client()
    response = stranger.post("/notes", data={"csrf_token": browser.token, "text": "sneaky"})
    assert response.status_code == 400


def test_json_requests_without_the_token_get_a_json_error(browser):
    response = browser.client.post("/api/chat", json={"message": "hi"})
    assert response.status_code == 400
    assert "reload" in response.get_json()["error"]


def test_pages_that_only_read_need_no_token(app):
    assert app.test_client().get("/notes").status_code == 200


# ---------- Notes ----------

def test_add_a_note(browser):
    page = browser.post("/notes", text="buy milk")
    assert "Note saved." in page and "buy milk" in page
    assert [n["text"] for n in db.get_notes()] == ["buy milk"]


def test_html_in_a_note_is_shown_as_text_not_run(browser):
    page = browser.post("/notes", text="<script>alert(1)</script> & <b>bold</b>")
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page
    assert "<b>bold</b>" not in page


def test_empty_and_too_long_notes_are_refused(browser):
    assert "Please write something first." in browser.post("/notes", text="   ")
    assert "under 300 characters" in browser.post("/notes", text="x" * 301)
    assert db.get_notes() == []


def test_newest_note_is_shown_first(browser):
    browser.post("/notes", text="older note")
    browser.post("/notes", text="newer note")
    page = browser.html("/notes")
    assert page.index("newer note") < page.index("older note")


def test_delete_a_note(browser):
    note_id = db.add_note("temporary")
    assert "Note deleted." in browser.post(f"/notes/{note_id}/delete")
    assert "already gone" in browser.post(f"/notes/{note_id}/delete")


def test_empty_notes_page_explains_what_to_do(browser):
    assert "No notes yet" in browser.html("/notes")


# ---------- To-dos ----------

def test_add_finish_and_delete_a_task(browser):
    assert "Task added." in browser.post("/todos", task="finish report")
    task_id = db.get_todos()[0]["id"]
    page = browser.post(f"/todos/{task_id}/done")
    assert "Task marked as done." in page and "Completed" in page and "item-done" in page
    assert "Task deleted." in browser.post(f"/todos/{task_id}/delete")
    assert db.get_todos(include_done=True) == []


def test_pending_and_finished_tasks_are_in_separate_lists(browser):
    done = db.add_todo("old task")
    db.add_todo("new task")
    db.complete_todo(done)
    page = browser.html("/todos")
    assert page.index("new task") < page.index("Completed") < page.index("old task")


def test_empty_and_too_long_tasks_are_refused(browser):
    assert "write the task" in browser.post("/todos", task="")
    assert "under 200 characters" in browser.post("/todos", task="y" * 201)


def test_finishing_a_missing_task_shows_a_red_message(browser):
    page = browser.post("/todos/99/done")
    assert "find that task" in page
    assert "alert-danger" in page


# ---------- Reminders ----------

def test_add_a_reminder(browser, clock):
    when = (clock() + timedelta(hours=2, minutes=5)).strftime("%Y-%m-%dT%H:%M")
    page = browser.post("/reminders", message="call mom", remind_at=when)
    assert "Reminder added." in page and "call mom" in page
    assert "in 2 h 5 min" in page
    assert db.get_pending_reminders()[0]["remind_at"] == "2026-12-21 16:35:00"


def test_the_time_picker_cannot_choose_the_past(browser, clock):
    assert 'min="2026-12-21T14:30"' in browser.html("/reminders")


@pytest.mark.parametrize("fields, problem", [
    ({"message": "", "remind_at": "2026-12-21T18:00"}, "what to remind you about"),
    ({"message": "x" * 201, "remind_at": "2026-12-21T18:00"}, "under 200 characters"),
    ({"message": "call", "remind_at": "nonsense"}, "valid date and time"),
    ({"message": "call", "remind_at": ""}, "valid date and time"),
    ({"message": "call", "remind_at": "2026-12-21T13:00"}, "already passed"),
])
def test_bad_reminders_are_refused(browser, clock, fields, problem):
    assert problem in browser.post("/reminders", **fields)
    assert db.get_pending_reminders() == []


def test_a_time_with_seconds_is_accepted(browser, clock):
    assert "Reminder added." in browser.post("/reminders", message="call", remind_at="2026-12-21T18:00:30")


def test_overdue_reminders_are_marked_in_red(browser, clock):
    db.add_reminder("late one", clock() - timedelta(minutes=5))
    page = browser.html("/reminders")
    assert "Due now" in page and "text-bg-danger" in page


def test_delete_a_reminder(browser, clock):
    reminder_id = db.add_reminder("temporary", clock() + timedelta(hours=1))
    assert "Reminder deleted." in browser.post(f"/reminders/{reminder_id}/delete")
    assert "already gone" in browser.post(f"/reminders/{reminder_id}/delete")


def test_due_reminders_endpoint_and_marking_them_done(browser, clock):
    due = db.add_reminder("pop up now", clock() - timedelta(minutes=1))
    db.add_reminder("later", clock() + timedelta(hours=1))
    assert browser.client.get("/api/reminders/due").get_json() == {"reminders": [{"id": due, "message": "pop up now"}]}
    response = browser.client.post(f"/api/reminders/{due}/done", headers={"X-CSRF-Token": browser.token})
    assert response.get_json() == {"ok": True}
    assert browser.client.get("/api/reminders/due").get_json() == {"reminders": []}


def test_marking_done_needs_the_token(browser, clock):
    due = db.add_reminder("pop up now", clock() - timedelta(minutes=1))
    assert browser.client.post(f"/api/reminders/{due}/done").status_code == 400
    assert len(db.get_due_reminders()) == 1


# ---------- Settings ----------

def test_the_settings_form_shows_the_current_values(browser):
    settings.set_value("default_city", "Jaipur")
    page = browser.html("/settings")
    assert 'value="Jaipur"' in page and "Indian" in page and "British" in page


def test_save_settings(browser):
    page = browser.post(
        "/settings", assistant_name="Friday", wake_word="  Friday ", default_city="Jaipur",
        voice_accent="co.uk", speak_replies="on", history_limit="12", news_count="3",
    )
    assert "Settings saved." in page
    assert settings.all_settings() == {
        "assistant_name": "Friday", "wake_word": "friday", "default_city": "Jaipur", "voice_accent": "co.uk",
        "speak_slowly": False, "speak_replies": True, "history_limit": 12, "news_count": 3,
    }


def test_unticked_switches_are_saved_as_off(browser):
    browser.post("/settings", assistant_name="Jarvis", wake_word="jarvis", default_city="Ranchi",
                 voice_accent="co.in", history_limit="10", news_count="5")
    assert settings.get("speak_replies") is False and settings.get("speak_slowly") is False


def test_bad_settings_are_explained_and_not_saved(browser):
    before = settings.all_settings()
    page = browser.post(
        "/settings", assistant_name="", wake_word="x", default_city="y", voice_accent="klingon",
        history_limit="500", news_count="abc",
    )
    assert "Assistant name must be 1 to 40 characters." in page
    assert "Please choose one of the listed accents." in page
    assert "History limit must be a number from 1 to 50." in page
    assert "News count must be a number from 1 to 10." in page
    assert settings.get("assistant_name") == before["assistant_name"]
    assert settings.get("voice_accent") == before["voice_accent"]


def test_clear_chat_memory(browser):
    db.add_chat_message("user", "hello")
    assert "Chat memory cleared." in browser.post("/settings/clear-memory")
    assert "no chat memory" in browser.post("/settings/clear-memory")


# ---------- Home ----------

def test_home_shows_the_counts_and_the_next_reminder(browser, clock):
    db.add_note("a")
    db.add_note("b")
    db.add_todo("c")
    db.add_reminder("drink water", clock() + timedelta(minutes=10))
    page = browser.html("/")
    assert re.findall(r'stat-number">(\d+)<', page) == ["2", "1", "1"]
    assert "Next: drink water, today at 02:40 PM" in page
    assert "Monday, 21 December 2026" in page


def test_home_uses_singular_and_plural_labels(browser):
    db.add_note("only one")
    page = browser.html("/")
    assert ">Note<" in page and "Pending tasks" in page


@pytest.mark.parametrize("hour, words", [(9, "Good morning"), (14, "Good afternoon"), (20, "Good evening")])
def test_greeting_depends_on_the_time_of_day(clock, hour, words):
    clock.current = clock.current.replace(hour=hour)
    assert greeting() == words


# ---------- Weather and news for the home page ----------

def test_weather_endpoint(browser, web):
    web.routes["geocoding"] = FakeResponse(GEO_JAIPUR)
    web.routes["open-meteo.com/v1/forecast"] = FakeResponse(FORECAST)
    data = browser.client.get("/api/weather").get_json()
    assert data["place"] == "Jaipur" and data["temperature"] == 19 and data["rain_chance"] == 10


def test_weather_endpoint_uses_the_default_city_or_the_one_asked_for(browser, web):
    web.routes["geocoding"] = FakeResponse(GEO_JAIPUR)
    web.routes["open-meteo.com/v1/forecast"] = FakeResponse(FORECAST)
    settings.set_value("default_city", "Pune")
    browser.client.get("/api/weather")
    browser.client.get("/api/weather?city=Mumbai")
    assert [call["params"]["name"] for call in web.calls if "geocoding" in call["url"]] == ["Pune", "Mumbai"]


def test_weather_endpoint_unknown_city(browser, web):
    web.routes["geocoding"] = FakeResponse({})
    response = browser.client.get("/api/weather?city=Nowhereville")
    assert response.status_code == 404
    assert "Nowhereville" in response.get_json()["error"]


def test_weather_endpoint_when_offline(browser, web):
    web.routes["geocoding"] = requests.exceptions.ConnectionError()
    response = browser.client.get("/api/weather")
    assert response.status_code == 502
    assert response.get_json()["error"] == "I can't reach the internet right now."


def test_news_endpoint(browser, web):
    web.routes["news.google"] = FakeResponse(content=rss("One - A", "Two - B", "Three - C"))
    settings.set_value("news_count", 2)
    headlines = browser.client.get("/api/news").get_json()["headlines"]
    assert [h["title"] for h in headlines] == ["One", "Two"]


def test_news_endpoint_when_offline(browser, web):
    web.routes["news.google"] = requests.exceptions.Timeout()
    response = browser.client.get("/api/news")
    assert response.status_code == 502


# ---------- The chat endpoint ----------

def test_chat_runs_a_skill_and_returns_the_replies(browser):
    status, data = browser.chat("add note buy milk")
    assert status == 200
    assert data == {"replies": ["Saved note 1: buy milk"]}
    assert [n["text"] for n in db.get_notes()] == ["buy milk"]


def test_chat_refuses_desktop_only_commands(browser):
    assert browser.chat("open whatsapp")[1]["replies"] == ["That command only works in the desktop app."]


def test_chat_sends_other_text_to_the_ai(browser, monkeypatch):
    asked = []
    monkeypatch.setattr(web, "chat_with_groq", lambda text: asked.append(text) or "AI says hi")
    assert browser.chat("explain gravity")[1] == {"replies": ["AI says hi"]}
    assert asked == ["explain gravity"]


def test_chat_does_not_ask_the_ai_when_a_skill_matches(browser, monkeypatch):
    monkeypatch.setattr(web, "chat_with_groq", lambda text: pytest.fail("the AI should not be called"))
    browser.chat("what time is it")


@pytest.mark.parametrize("payload", [
    {"message": ""}, {"message": "   "}, {}, {"message": None},
    {"message": 123}, {"message": ["a list"]},            # the message must be text
    ["not", "an", "object"], "just a string", 42,          # the whole request must be an object
])
def test_chat_rejects_empty_or_invalid_messages(browser, payload):
    response = browser.client.post("/api/chat", json=payload, headers={"X-CSRF-Token": browser.token})
    assert response.status_code == 400


def test_chat_rejects_a_message_that_is_not_json(browser):
    response = browser.client.post("/api/chat", data="plain text", content_type="text/plain",
                                   headers={"X-CSRF-Token": browser.token})
    assert response.status_code == 400


def test_chat_rejects_very_long_messages(browser):
    status, data = browser.chat("x" * 501)
    assert status == 400 and "under 500" in data["error"]


def test_chat_survives_an_unexpected_crash(browser, monkeypatch, caplog):
    def broken(text):
        raise RuntimeError("kaboom")

    monkeypatch.setattr(web, "run_command", broken)
    status, data = browser.chat("anything")
    assert status == 200
    assert "Sorry, something went wrong" in data["replies"][0]
    assert "kaboom" in caplog.text


def test_parallel_chats_each_get_their_own_replies(app):
    results = {}

    def worker(number):
        browser = Browser(app.test_client())
        results[number] = browser.chat(f"add note concurrent {number}")[1]["replies"]

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    for number in range(6):
        assert results[number] == [f"Saved note {results[number][0].split()[2].rstrip(':')}: concurrent {number}"]
    assert len(db.get_notes()) == 6


# ---------- Small helper functions ----------

@pytest.mark.parametrize("value, shown", [
    ("2026-12-21 14:03:11", "21 Dec, 2:03 PM"),
    ("2026-12-05 00:05:00", "5 Dec, 12:05 AM"),
    ("2026-12-05 12:00:00", "5 Dec, 12:00 PM"),
    ("2026-01-31 23:59:59", "31 Jan, 11:59 PM"),
])
def test_friendly_time(value, shown):
    assert friendly_time(value) == shown


@pytest.mark.parametrize("delta, shown", [
    (timedelta(seconds=-5), "Due now"),
    (timedelta(0), "Due now"),
    (timedelta(seconds=30), "in under a minute"),
    (timedelta(minutes=25), "in 25 min"),
    (timedelta(hours=2, minutes=5), "in 2 h 5 min"),
    (timedelta(hours=24), "in 1 day"),
    (timedelta(hours=49), "in 2 days"),
])
def test_time_until(delta, shown):
    now = datetime(2026, 12, 21, 14, 30)
    assert time_until(now + delta, now) == shown


@pytest.mark.parametrize("text, expected", [
    ("2026-12-21T17:30", datetime(2026, 12, 21, 17, 30)),
    ("2026-12-21T17:30:45", datetime(2026, 12, 21, 17, 30, 45)),
    ("", None), ("nonsense", None), ("2026-13-45T25:61", None),
])
def test_parse_when(text, expected):
    assert parse_when(text) == expected
