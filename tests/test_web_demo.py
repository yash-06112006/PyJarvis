"""Tests for the website in demo mode: the public online version."""
import re

import pytest

from jarvis import ai, config, settings
from jarvis import database as db
from jarvis.web import create_app
from tests.fakes import FORECAST, GEO_JAIPUR, FakeResponse


class Visitor:
    """A pretend visitor with their own browser, coming from one internet address."""

    def __init__(self, app, address="203.0.113.7"):
        self.client = app.test_client()
        self.client.environ_base["HTTP_X_FORWARDED_FOR"] = address     # what Render adds in front of the site
        self.token = None
        response = self.client.get("/")
        if response.status_code == 200:
            self.token = re.search(r'name="csrf-token" content="([0-9a-f]+)"', response.get_data(as_text=True)).group(1)

    def html(self, url):
        return self.client.get(url).get_data(as_text=True)

    def post(self, url, **data):
        response = self.client.post(url, data={"csrf_token": self.token, **data}, follow_redirects=True)
        return response.get_data(as_text=True)

    def chat(self, message):
        response = self.client.post("/api/chat", json={"message": message}, headers={"X-CSRF-Token": self.token})
        return response.status_code, response.get_json()


class FakeGroq:
    def __init__(self):
        self.requests = []
        self.chat = self
        self.completions = self

    def create(self, messages, model):
        self.requests.append(messages)
        message = type("Message", (), {"content": "AI answer"})()
        return type("Reply", (), {"choices": [type("Choice", (), {"message": message})()]})()


@pytest.fixture
def fake_ai(monkeypatch):
    fake = FakeGroq()
    monkeypatch.setattr(ai, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(ai, "_client", fake)
    return fake


@pytest.fixture
def data_dir(tmp_path):
    return tmp_path / "visitors"


@pytest.fixture
def app(data_dir):
    return create_app(demo_mode=True, data_dir=data_dir)


def stat_numbers(page):
    return re.findall(r'stat-number">(\d+)<', page)


# ---------- Every visitor has private data ----------

def test_a_new_visitor_sees_the_sample_data(app):
    assert stat_numbers(Visitor(app).html("/")) == ["3", "3", "3"]


def test_visitors_cannot_see_each_others_notes(app):
    alice, bob = Visitor(app), Visitor(app, address="198.51.100.2")
    alice.post("/notes", text="alice's secret plan")
    assert "alice's secret plan" in alice.html("/notes").replace("&#39;", "'")
    assert "secret plan" not in bob.html("/notes")
    assert stat_numbers(bob.html("/")) == ["3", "3", "3"]


def test_a_visitor_keeps_their_data_between_requests(app):
    visitor = Visitor(app)
    visitor.chat("add note remember this")
    assert "remember this" in visitor.chat("show my notes")[1]["replies"][0]


def test_the_ai_never_sees_another_visitors_conversation(app, fake_ai):
    alice, bob = Visitor(app), Visitor(app, address="198.51.100.2")
    alice.chat("my secret number is 4242")
    bob.chat("what is my secret number?")
    sent_for_bob = " ".join(message["content"] for message in fake_ai.requests[-1])
    assert "4242" not in sent_for_bob


def test_clearing_the_chat_memory_only_affects_that_visitor(app, fake_ai):
    alice, bob = Visitor(app), Visitor(app, address="198.51.100.2")
    alice.chat("alice question")
    bob.chat("bob question")
    alice.post("/settings/clear-memory")
    bob.chat("bob again")
    sent = " ".join(message["content"] for message in fake_ai.requests[-1])
    assert "bob question" in sent


def test_each_visitor_gets_exactly_one_database_file(app, data_dir):
    visitor = Visitor(app)
    for url in ["/", "/notes", "/todos", "/reminders", "/settings", "/chat"]:
        visitor.html(url)
    visitor.chat("add note hello")
    assert len(list(data_dir.glob("*.db"))) == 1


def test_the_normal_database_is_never_touched_by_visitors(app):
    visitor = Visitor(app)
    visitor.post("/notes", text="demo note")
    visitor.chat("add todo demo task")
    assert db.get_notes() == [] and db.get_todos() == []


def test_the_database_switch_is_undone_after_every_request(app):
    Visitor(app).html("/")
    assert db._db_override.get() is None
    assert not __import__("jarvis.demo", fromlist=["x"]).is_active()


def test_static_files_the_health_check_and_missing_pages_create_no_databases(app, data_dir):
    client = app.test_client()
    client.get("/static/style.css")
    client.get("/healthz")
    client.get("/no-such-page")
    assert list(data_dir.glob("*.db")) == []


def test_a_forged_visitor_id_is_replaced(app, data_dir, tmp_path):
    visitor = Visitor(app)
    with visitor.client.session_transaction() as session:
        session["visitor"] = "../../evil"
    visitor.html("/")
    with visitor.client.session_transaction() as session:
        assert session["visitor"] != "../../evil"
    assert not (tmp_path / "evil.db").exists()
    assert all(path.parent == data_dir for path in data_dir.glob("**/*.db"))


# ---------- Settings are locked ----------

def test_the_settings_page_is_locked(app):
    page = Visitor(app).html("/settings")
    assert "locked in the online demo" in page
    assert "<fieldset disabled>" in page


def test_saving_settings_is_refused(app):
    visitor = Visitor(app)
    before = settings.all_settings()
    page = visitor.post("/settings", assistant_name="Hacked", wake_word="x", default_city="Nowhere",
                        voice_accent="com", history_limit="5", news_count="2")
    assert "Settings are locked in the online demo." in page
    assert settings.all_settings() == before


@pytest.mark.parametrize("command", ["set my city to Paris", "mute", "unmute"])
def test_the_chat_cannot_change_settings(app, command):
    before = settings.all_settings()
    assert Visitor(app).chat(command)[1]["replies"] == ["Settings can't be changed in the online demo."]
    assert settings.all_settings() == before


def test_showing_the_settings_still_works(app):
    assert "My name is" in Visitor(app).chat("show my settings")[1]["replies"][0]


def test_settings_skills_work_normally_outside_the_demo():
    normal = create_app(demo_mode=False)
    browser = Visitor(normal)
    assert browser.chat("set my city to Paris")[1]["replies"] == ["Okay, your default city is now Paris."]


# ---------- What visitors see ----------

def test_the_demo_banner_is_shown_in_demo_mode_only(app):
    assert "Online demo" in Visitor(app).html("/")
    assert "Online demo" not in Visitor(create_app(demo_mode=False)).html("/")


def test_the_weather_credit_is_shown_in_both_modes(app):
    assert "open-meteo.com" in Visitor(app).html("/")
    assert "open-meteo.com" in Visitor(create_app(demo_mode=False)).html("/")


def test_the_reminders_page_names_the_time_zone(app):
    assert "Asia/Kolkata time" in Visitor(app).html("/reminders")


def test_the_health_check_answers_without_a_cookie(app):
    response = app.test_client().get("/healthz")
    assert response.status_code == 200 and response.get_data(as_text=True) == "ok"
    assert "Set-Cookie" not in response.headers


# ---------- Safety headers and cookies ----------

def test_pages_carry_safety_headers(app):
    response = app.test_client().get("/")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "same-origin"
    assert response.headers["Cache-Control"] == "no-store"


def test_static_files_may_be_cached(app):
    response = app.test_client().get("/static/style.css")
    assert response.headers.get("Cache-Control") != "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_the_cookie_is_secure_only_when_switched_on(monkeypatch, data_dir):
    monkeypatch.setattr(config, "SECURE_COOKIES", True)
    secure = create_app(demo_mode=True, data_dir=data_dir).test_client().get("/")
    assert "Secure" in secure.headers["Set-Cookie"]
    monkeypatch.setattr(config, "SECURE_COOKIES", False)
    plain = create_app(demo_mode=True, data_dir=data_dir).test_client().get("/")
    assert "Secure" not in plain.headers["Set-Cookie"]


def test_the_cookie_cannot_be_read_by_scripts(app):
    cookie = app.test_client().get("/").headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie


def test_huge_requests_are_refused(app):
    visitor = Visitor(app)
    big = visitor.client.post("/api/chat", data=b"x" * 40_000, content_type="application/json",
                              headers={"X-CSRF-Token": visitor.token})
    assert big.status_code == 413 and "too large" in big.get_json()["error"]
    form = visitor.client.post("/notes", data={"csrf_token": visitor.token, "text": "y" * 40_000})
    assert form.status_code == 413


# ---------- Limits ----------

def test_a_visitor_can_send_20_chat_messages_in_ten_minutes(app):
    visitor = Visitor(app)
    assert [visitor.chat("what time is it")[0] for _ in range(20)] == [200] * 20
    status, data = visitor.chat("what time is it")
    assert status == 429 and "too quickly" in data["error"]


def test_the_chat_limit_counts_each_visitor_separately(app):
    first, second = Visitor(app), Visitor(app)
    for _ in range(20):
        first.chat("what time is it")
    assert first.chat("what time is it")[0] == 429
    assert second.chat("what time is it")[0] == 200


def test_one_internet_address_cannot_get_around_the_limit_with_new_visitors(app):
    for _ in range(3):
        visitor = Visitor(app)                       # three visitors from the same address...
        for _ in range(20):
            assert visitor.chat("what time is it")[0] == 200
    assert Visitor(app).chat("what time is it")[0] == 429     # ...use up that address's allowance


def test_the_limit_comes_back_for_other_addresses(app):
    for _ in range(3):
        visitor = Visitor(app)
        for _ in range(20):
            visitor.chat("what time is it")
    assert Visitor(app, address="198.51.100.99").chat("what time is it")[0] == 200


def test_too_many_new_visitors_from_one_address_are_slowed_down(app):
    for _ in range(10):
        assert Visitor(app).token is not None
    blocked = app.test_client()
    blocked.environ_base["HTTP_X_FORWARDED_FOR"] = "203.0.113.7"
    response = blocked.get("/")
    assert response.status_code == 429
    assert "Please slow down" in response.get_data(as_text=True)


def test_other_addresses_can_still_arrive(app):
    for _ in range(10):
        Visitor(app)
    assert Visitor(app, address="198.51.100.99").token is not None


def test_weather_and_news_lookups_are_limited_per_visitor(app, web):
    web.routes["geocoding"] = FakeResponse(GEO_JAIPUR)
    web.routes["open-meteo.com/v1/forecast"] = FakeResponse(FORECAST)
    visitor = Visitor(app)
    assert [visitor.client.get("/api/weather").status_code for _ in range(60)] == [200] * 60
    refused = visitor.client.get("/api/weather")
    assert refused.status_code == 429 and "Too many lookups" in refused.get_json()["error"]
    assert visitor.client.get("/api/news").status_code == 429               # the lookups share one allowance


def test_the_ai_has_a_daily_limit_for_everybody(monkeypatch, data_dir, fake_ai):
    monkeypatch.setattr(config, "AI_DAILY_LIMIT", 2)
    app = create_app(demo_mode=True, data_dir=data_dir)
    first, second = Visitor(app), Visitor(app, address="198.51.100.2")
    assert first.chat("explain gravity")[1]["replies"] == ["AI answer"]
    assert second.chat("explain tides")[1]["replies"] == ["AI answer"]
    reply = first.chat("explain light")[1]["replies"][0]
    assert "reached its limit for today" in reply
    assert len(fake_ai.requests) == 2                                         # the third never reached the AI


def test_skills_still_work_after_the_ai_limit_is_reached(monkeypatch, data_dir, fake_ai):
    monkeypatch.setattr(config, "AI_DAILY_LIMIT", 0)
    visitor = Visitor(create_app(demo_mode=True, data_dir=data_dir))
    assert "reached its limit" in visitor.chat("explain gravity")[1]["replies"][0]
    assert "The current time is" in visitor.chat("what time is it")[1]["replies"][0]


def test_skills_do_not_use_up_the_ai_limit(monkeypatch, data_dir, fake_ai):
    monkeypatch.setattr(config, "AI_DAILY_LIMIT", 1)
    visitor = Visitor(create_app(demo_mode=True, data_dir=data_dir))
    for _ in range(5):
        visitor.chat("what time is it")
    assert visitor.chat("explain gravity")[1]["replies"] == ["AI answer"]


# ---------- Normal (non-demo) mode is unchanged ----------

def test_normal_mode_has_no_limits_and_no_visitor_files(data_dir):
    normal = create_app(demo_mode=False, data_dir=data_dir)
    visitor = Visitor(normal)
    assert [visitor.chat("what time is it")[0] for _ in range(30)] == [200] * 30
    assert not data_dir.exists()


def test_normal_mode_uses_the_normal_database():
    visitor = Visitor(create_app(demo_mode=False))
    visitor.chat("add note in the normal database")
    assert [n["text"] for n in db.get_notes()] == ["in the normal database"]
