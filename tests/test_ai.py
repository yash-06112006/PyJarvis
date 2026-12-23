"""Tests for the AI chat function. The real Groq service is replaced by a fake one."""
import pytest

from jarvis import ai, settings
from jarvis import database as db


class FakeGroq:
    """Stands in for the Groq client and remembers what it was asked."""

    def __init__(self, answer="  Hello there.  ", error=None):
        self.answer, self.error, self.requests = answer, error, []
        self.chat = self
        self.completions = self

    def create(self, messages, model):
        self.requests.append({"messages": messages, "model": model})
        if self.error:
            raise self.error
        message = type("Message", (), {"content": self.answer})()
        return type("Reply", (), {"choices": [type("Choice", (), {"message": message})()]})()


@pytest.fixture
def groq(monkeypatch):
    fake = FakeGroq()
    monkeypatch.setattr(ai, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(ai, "_client", fake)
    return fake


def test_answer_is_returned_without_extra_spaces(groq):
    assert ai.chat_with_groq("hi") == "Hello there."


def test_the_request_has_a_system_prompt_the_question_and_the_right_model(groq):
    ai.chat_with_groq("what is python")
    request = groq.requests[0]
    assert request["model"] == ai.GROQ_MODEL
    assert request["messages"][0]["role"] == "system"
    assert request["messages"][-1] == {"role": "user", "content": "what is python"}


def test_system_prompt_uses_the_assistant_name_and_asks_for_short_plain_answers(groq):
    settings.set_value("assistant_name", "Friday")
    ai.chat_with_groq("hi")
    prompt = groq.requests[0]["messages"][0]["content"]
    assert "Friday" in prompt and "short" in prompt and "plain text" in prompt


def test_the_exchange_is_remembered(groq):
    ai.chat_with_groq("my favourite colour is blue")
    assert db.get_recent_chat() == [
        {"role": "user", "content": "my favourite colour is blue"},
        {"role": "assistant", "content": "Hello there."},
    ]


def test_earlier_messages_are_sent_with_the_next_question(groq):
    ai.chat_with_groq("my favourite colour is blue")
    ai.chat_with_groq("what is my favourite colour?")
    sent = groq.requests[1]["messages"]
    assert [m["role"] for m in sent] == ["system", "user", "assistant", "user"]
    assert sent[1]["content"] == "my favourite colour is blue"


def test_only_the_last_few_messages_are_sent(groq):
    settings.set_value("history_limit", 4)
    for number in range(6):
        ai.chat_with_groq(f"question {number}")
    sent = groq.requests[-1]["messages"]
    assert len(sent) == 1 + 4 + 1          # system + remembered messages + the new question
    assert sent[1]["content"] == "question 3"


def test_a_failed_request_is_not_remembered_and_gives_a_friendly_message(groq):
    groq.error = RuntimeError("model gone")
    answer = ai.chat_with_groq("hi")
    assert "couldn't get an answer from the AI" in answer
    assert "model gone" not in answer            # technical details stay in the log, not in the chat
    assert db.get_recent_chat() == []


def test_a_failed_request_is_written_to_the_log(groq, caplog):
    groq.error = RuntimeError("model gone")
    ai.chat_with_groq("hi")
    assert "AI request failed" in caplog.text and "model gone" in caplog.text


def test_missing_api_key_gives_a_clear_message_and_makes_no_request(monkeypatch):
    fake = FakeGroq()
    monkeypatch.setattr(ai, "GROQ_API_KEY", None)
    monkeypatch.setattr(ai, "_client", fake)
    assert "Groq API key is missing" in ai.chat_with_groq("hi")
    assert fake.requests == []


def test_the_client_is_only_created_when_first_needed(monkeypatch):
    created = []
    monkeypatch.setattr(ai, "Groq", lambda api_key: created.append(api_key) or FakeGroq())
    monkeypatch.setattr(ai, "GROQ_API_KEY", "abc")
    monkeypatch.setattr(ai, "_client", None)
    assert created == []
    ai.chat_with_groq("one")
    ai.chat_with_groq("two")
    assert created == ["abc"]                     # created once, then reused
