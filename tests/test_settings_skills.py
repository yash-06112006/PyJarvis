"""Tests for the skills that change settings: city, mute and unmute."""
import pytest

from jarvis import settings


@pytest.mark.parametrize("text, city", [
    ("set my city to jaipur", "Jaipur"),
    ("change city to new delhi", "New Delhi"),
    ("my city is mumbai?", "Mumbai"),
    ("change my city to Navi Mumbai", "Navi Mumbai"),
])
def test_set_city(ask, text, city):
    matched, replies = ask(text)
    assert matched
    assert replies == [f"Okay, your default city is now {city}."]
    assert settings.get("default_city") == city


def test_set_city_without_a_name_changes_nothing(ask):
    before = settings.get("default_city")
    assert "Which city?" in ask("set my city")[1][0]
    assert settings.get("default_city") == before


def test_mute_and_unmute(ask):
    assert settings.get("speak_replies") is True
    assert "stay quiet" in ask("mute")[1][0]
    assert settings.get("speak_replies") is False
    assert ask("unmute")[1] == ["I can speak again."]
    assert settings.get("speak_replies") is True


@pytest.mark.parametrize("off, on", [("turn off voice", "turn on voice"), ("voice off", "voice on"), ("be silent", "speak again")])
def test_other_ways_to_mute_and_unmute(ask, off, on):
    ask(off)
    assert settings.get("speak_replies") is False
    ask(on)
    assert settings.get("speak_replies") is True


def test_unmute_is_not_mistaken_for_mute(ask):
    settings.set_value("speak_replies", False)
    ask("unmute")
    assert settings.get("speak_replies") is True


def test_show_settings(ask):
    settings.set_value("default_city", "Jaipur")
    settings.set_value("voice_accent", "co.uk")
    reply = ask("show my settings")[1][0]
    assert "My name is Jarvis" in reply
    assert "wake word is jarvis" in reply
    assert "default city is Jaipur" in reply
    assert "British accent" in reply
    assert "last 10 messages" in reply


def test_show_settings_when_muted(ask):
    settings.set_value("speak_replies", False)
    assert "muted" in ask("show settings")[1][0]
