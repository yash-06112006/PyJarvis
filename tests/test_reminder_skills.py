"""Tests for the reminder and timer skills."""
from datetime import datetime, timedelta

import pytest

from jarvis import database as db
from jarvis import reminder_skills
from jarvis.reminder_skills import describe


# ---------- Describing times in words ----------

def test_describe_today_tomorrow_and_later(clock):
    assert describe(datetime(2026, 12, 21, 17, 30)) == "today at 05:30 PM"
    assert describe(datetime(2026, 12, 22, 8, 0)) == "tomorrow at 08:00 AM"
    assert describe(datetime(2026, 12, 25, 9, 5)) == "December 25 at 09:05 AM"


def test_clean_message_removes_the_trigger_and_filler_words():
    assert reminder_skills._clean_message("remind me to drink water") == "drink water"
    assert reminder_skills._clean_message("set a reminder to call mom") == "call mom"
    assert reminder_skills._clean_message("remind me") == ""
    assert reminder_skills._clean_message("Remind me that the Meeting is at noon") == "the Meeting is at noon"


# ---------- Adding reminders ----------

def test_remind_me_in_ten_minutes(ask, clock):
    matched, replies = ask("remind me in 10 minutes to drink water")
    assert matched
    assert replies == ["Okay, reminder 1 is set for today at 02:40 PM: drink water."]
    saved = db.get_pending_reminders()[0]
    assert saved["message"] == "drink water"
    assert saved["remind_at"] == "2026-12-21 14:40:00"


@pytest.mark.parametrize("text", [
    "remind me in 10 minutes to drink water",
    "remind me to drink water in 10 minutes",
    "set a reminder in 10 minutes to drink water",
    "set a remainder in 10 minutes to drink water",     # "reminder" is often misheard as "remainder"
    "add a reminder in 10 minutes to drink water",
])
def test_different_ways_of_asking_give_the_same_reminder(ask, clock, text):
    ask(text)
    saved = db.get_pending_reminders()[0]
    assert (saved["message"], saved["remind_at"]) == ("drink water", "2026-12-21 14:40:00")


def test_reminder_for_tomorrow_morning(ask, clock):
    replies = ask("remind me tomorrow at 8 am to go to the gym")[1]
    assert replies == ["Okay, reminder 1 is set for tomorrow at 08:00 AM: go to the gym."]
    assert db.get_pending_reminders()[0]["remind_at"] == "2026-12-22 08:00:00"


def test_reminder_without_a_message_gets_a_default_one(ask, clock):
    ask("set a reminder for 10 seconds")
    assert db.get_pending_reminders()[0]["message"] == "this is the reminder you asked for"


def test_reminder_without_a_time_explains_how_to_ask(ask, clock):
    matched, replies = ask("remind me to buy milk")
    assert matched
    assert replies[0].startswith("I couldn't understand the time.")
    assert "remind me in 10 minutes" in replies[0]
    assert db.get_pending_reminders() == []


def test_message_keeps_its_capital_letters(ask, clock):
    ask("Remind me in 5 minutes to Call Mom")
    assert db.get_pending_reminders()[0]["message"] == "Call Mom"


# ---------- Timers ----------

def test_timer(ask, clock):
    replies = ask("set a timer for 5 minutes")[1]
    assert replies == ["Timer 1 is set for today at 02:35 PM."]
    saved = db.get_pending_reminders()[0]
    assert saved["message"] == "your timer is up"
    assert saved["remind_at"] == "2026-12-21 14:35:00"


def test_timer_without_a_length(ask, clock):
    assert "For how long?" in ask("set a timer")[1][0]
    assert db.get_pending_reminders() == []


# ---------- Showing and deleting ----------

def test_show_reminders_when_there_are_none(ask, clock):
    assert ask("show my reminders")[1] == ["You have no upcoming reminders."]


def test_show_reminders(ask, clock):
    db.add_reminder("drink water", clock() + timedelta(minutes=10))
    assert ask("show my reminders")[1] == [
        "You have 1 upcoming reminder. Reminder 1: drink water, today at 02:40 PM."
    ]
    db.add_reminder("call mom", clock() + timedelta(days=1))
    reply = ask("show reminders")[1][0]
    assert reply.startswith("You have 2 upcoming reminders.")
    assert "Reminder 2: call mom, tomorrow at 02:30 PM." in reply


def test_delete_reminder(ask, clock):
    db.add_reminder("temporary", clock() + timedelta(hours=1))
    assert ask("delete reminder 1")[1] == ["Deleted reminder 1."]
    assert ask("cancel reminder 1")[1] == ["I couldn't find reminder 1."]
    assert ask("delete reminder")[1] == ["Which reminder? For example, say delete reminder 2."]
