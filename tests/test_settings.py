"""Tests for settings.json: defaults, saving, and protection against bad values."""
import json

import pytest

from jarvis import settings


def read_file():
    return json.loads(settings.SETTINGS_PATH.read_text(encoding="utf-8"))


def reload_from_disk(monkeypatch):
    monkeypatch.setattr(settings, "_cache", None)


# ---------- First run ----------

def test_file_is_created_with_defaults_on_first_use():
    assert not settings.SETTINGS_PATH.exists()
    assert settings.get("assistant_name") == "Jarvis"
    assert settings.SETTINGS_PATH.exists()
    assert read_file() == settings.DEFAULTS


def test_every_default_can_be_read():
    for key, value in settings.DEFAULTS.items():
        assert settings.get(key) == value


def test_unknown_setting_raises_key_error():
    with pytest.raises(KeyError):
        settings.get("not_a_setting")


# ---------- Changing settings ----------

def test_changes_are_saved_to_disk_and_survive_a_reload(monkeypatch):
    assert settings.set_value("default_city", "Jaipur") is True
    assert read_file()["default_city"] == "Jaipur"
    reload_from_disk(monkeypatch)
    assert settings.get("default_city") == "Jaipur"


def test_a_change_to_one_setting_leaves_the_others_alone():
    settings.set_value("news_count", 3)
    assert settings.get("news_count") == 3
    assert settings.get("history_limit") == settings.DEFAULTS["history_limit"]


def test_booleans_can_be_switched():
    assert settings.set_value("speak_replies", False) is True
    assert settings.get("speak_replies") is False


def test_text_values_are_trimmed():
    settings.set_value("default_city", "  New Delhi  ")
    assert settings.get("default_city") == "New Delhi"


def test_wake_word_is_always_lowercase():
    assert settings.set_value("wake_word", "  FRIDAY ") is True
    assert settings.get("wake_word") == "friday"


def test_all_settings_returns_a_copy():
    copy = settings.all_settings()
    copy["default_city"] = "Changed outside"
    assert settings.get("default_city") != "Changed outside"


# ---------- Bad values are refused ----------

@pytest.mark.parametrize("key, value", [
    ("history_limit", 0),            # must be at least 1
    ("history_limit", -5),
    ("history_limit", "ten"),        # wrong type
    ("history_limit", 2.5),
    ("news_count", True),            # a boolean is not a number here
    ("speak_replies", "yes"),        # wrong type
    ("assistant_name", ""),          # not empty
    ("assistant_name", "   "),
    ("assistant_name", 42),
    ("voice_accent", "klingon"),     # not one of the allowed accents
    ("no_such_setting", 1),
])
def test_bad_values_are_refused_and_change_nothing(key, value):
    before = settings.all_settings()
    assert settings.set_value(key, value) is False
    assert settings.all_settings() == before


@pytest.mark.parametrize("accent", sorted(settings.ACCENTS))
def test_every_allowed_accent_is_accepted(accent):
    assert settings.set_value("voice_accent", accent) is True
    assert settings.get("voice_accent") == accent


# ---------- Damaged or unusual files ----------

def test_missing_keys_use_defaults(monkeypatch):
    settings.SETTINGS_PATH.write_text(json.dumps({"assistant_name": "Friday"}), encoding="utf-8")
    reload_from_disk(monkeypatch)
    assert settings.get("assistant_name") == "Friday"
    assert settings.get("news_count") == settings.DEFAULTS["news_count"]


def test_values_of_the_wrong_type_in_the_file_use_defaults(monkeypatch):
    bad = {"history_limit": "many", "speak_replies": "yes", "voice_accent": "klingon", "news_count": 0}
    settings.SETTINGS_PATH.write_text(json.dumps(bad), encoding="utf-8")
    reload_from_disk(monkeypatch)
    for key in bad:
        assert settings.get(key) == settings.DEFAULTS[key]


def test_extra_keys_in_the_file_are_ignored(monkeypatch):
    settings.SETTINGS_PATH.write_text(json.dumps({"surprise": 1}), encoding="utf-8")
    reload_from_disk(monkeypatch)
    assert "surprise" not in settings.all_settings()


def test_a_broken_file_falls_back_to_defaults_and_is_left_untouched(monkeypatch):
    settings.SETTINGS_PATH.write_text("{ this is not json", encoding="utf-8")
    reload_from_disk(monkeypatch)
    assert settings.get("assistant_name") == "Jarvis"
    assert settings.SETTINGS_PATH.read_text(encoding="utf-8") == "{ this is not json"


def test_a_file_that_is_not_a_json_object_falls_back_to_defaults(monkeypatch):
    settings.SETTINGS_PATH.write_text("[1, 2, 3]", encoding="utf-8")
    reload_from_disk(monkeypatch)
    assert settings.all_settings() == settings.DEFAULTS