"""Tests for the time parser that understands phrases like 'in 10 minutes' and 'at 5 pm'."""
from datetime import datetime, timedelta

import pytest

from jarvis.timeparse import _to_int, find_time

NOW = datetime(2026, 12, 19, 14, 30, 15)  # Saturday, 2:30 PM


def at(day, hour, minute=0):
    return datetime(2026, 12, day, hour, minute)


# ---------- Relative times: "in 10 minutes" ----------

@pytest.mark.parametrize("text, delta", [
    ("remind me in 10 minutes to drink water", timedelta(minutes=10)),
    ("remind me in ten minutes to drink water", timedelta(minutes=10)),
    ("remind me in 1 minute to drink water", timedelta(minutes=1)),
    ("remind me in a minute to drink water", timedelta(minutes=1)),
    ("remind me in an hour to drink water", timedelta(hours=1)),
    ("remind me in 2 hours to drink water", timedelta(hours=2)),
    ("remind me in half an hour to drink water", timedelta(minutes=30)),
    ("remind me in forty five minutes to drink water", timedelta(minutes=45)),
    ("remind me in twenty-one minutes to drink water", timedelta(minutes=21)),
    ("remind me in 90 seconds to drink water", timedelta(seconds=90)),
    ("remind me in 3 days to drink water", timedelta(days=3)),
    ("remind me in 5 mins to drink water", timedelta(minutes=5)),
    ("remind me in 2 hrs to drink water", timedelta(hours=2)),
    ("REMIND ME IN 10 MINUTES TO DRINK WATER", timedelta(minutes=10)),
])
def test_relative_time(text, delta):
    when, _ = find_time(text, NOW)
    assert when == NOW + delta


def test_time_words_are_removed_from_the_message():
    assert find_time("remind me in 10 minutes to drink water", NOW)[1] == "remind me to drink water"
    assert find_time("remind me to drink water in 10 minutes", NOW)[1] == "remind me to drink water"


def test_original_capital_letters_are_kept():
    assert find_time("Remind me in 5 minutes to Call Mom", NOW)[1] == "Remind me to Call Mom"


@pytest.mark.parametrize("text, seconds", [
    ("set a timer for 5 minutes", 300),
    ("set a timer for 90 seconds", 90),
    ("timer for 2 hours", 7200),
])
def test_timer_phrases(text, seconds):
    assert find_time(text, NOW)[0] == NOW + timedelta(seconds=seconds)


# ---------- Clock times: "at 5 pm" ----------

@pytest.mark.parametrize("text, expected", [
    ("remind me at 5 pm to call mom", at(19, 17, 0)),
    ("remind me at 5:30 p.m. to call mom", at(19, 17, 30)),
    ("remind me at 5.30 pm to call mom", at(19, 17, 30)),
    ("remind me at 17:45 to leave", at(19, 17, 45)),
    ("remind me for 5 pm to call mom", at(19, 17, 0)),
    ("remind me by 6 pm to submit", at(19, 18, 0)),
])
def test_clock_time_later_today(text, expected):
    assert find_time(text, NOW)[0] == expected


@pytest.mark.parametrize("text, expected", [
    ("remind me at 9 am to wake up", at(20, 9, 0)),        # 9 AM has passed, so tomorrow
    ("remind me at 12 pm to eat", at(20, 12, 0)),          # noon has passed
    ("remind me at 12 am to sleep", at(20, 0, 0)),         # midnight is tomorrow
])
def test_clock_time_that_already_passed_moves_to_tomorrow(text, expected):
    assert find_time(text, NOW)[0] == expected


def test_clock_times_are_exact_to_the_minute():
    when, _ = find_time("remind me at 5 pm to call", NOW)
    assert when.second == 0 and when.microsecond == 0


def test_tomorrow_with_a_time():
    when, rest = find_time("remind me tomorrow at 8 am to go to the gym", NOW)
    assert when == at(20, 8, 0)
    assert rest == "remind me to go to the gym"


def test_tomorrow_alone_means_9_am():
    when, rest = find_time("remind me tomorrow to pay the fees", NOW)
    assert when == at(20, 9, 0)
    assert rest == "remind me to pay the fees"


def test_today_is_removed_from_the_message():
    when, rest = find_time("remind me today at 6 pm to study", NOW)
    assert when == at(19, 18, 0)
    assert "today" not in rest


# ---------- Times without am or pm ----------

@pytest.mark.parametrize("now, text, expected", [
    # "at 2" at 2:30 PM: 2 PM is over, so it means 2 PM tomorrow (not 2 AM)
    (NOW, "remind me at 2 to join", at(20, 14, 0)),
    # "at 5" in the afternoon means 5 PM today
    (NOW, "remind me at 5 to call", at(19, 17, 0)),
    # "at 2" in the morning means 2 PM today
    (datetime(2026, 12, 19, 10, 0), "remind me at 2 to join", at(19, 14, 0)),
    # "at 8" late at night means 8 AM tomorrow
    (datetime(2026, 12, 19, 22, 0), "remind me at 8 to wake up", at(20, 8, 0)),
    # "at 8" in the morning, early, means 8 AM today
    (datetime(2026, 12, 19, 6, 0), "remind me at 8 to wake up", at(19, 8, 0)),
])
def test_time_without_am_or_pm_picks_the_sensible_one(now, text, expected):
    assert find_time(text, now)[0] == expected


# ---------- Things that are not times ----------

@pytest.mark.parametrize("text", [
    "remind me to buy milk",
    "remind me in a while to rest",
    "remind me at 25 to leave",       # there is no 25 o'clock
    "remind me at 5:75 to leave",     # there is no minute 75
    "",
])
def test_no_time_found(text):
    when, rest = find_time(text, NOW)
    assert when is None
    assert rest == text


# ---------- Number words ----------

@pytest.mark.parametrize("token, number", [
    ("10", 10), ("a", 1), ("an", 1), ("one", 1), ("nineteen", 19),
    ("twenty", 20), ("forty five", 45), ("twenty-one", 21), ("fifty nine", 59),
])
def test_number_words(token, number):
    assert _to_int(token) == number