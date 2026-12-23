"""Tests for the background reminder checker."""
import pytest

from jarvis import reminders
from datetime import timedelta
from jarvis import database as db


@pytest.fixture
def said(monkeypatch):
    lines = []
    monkeypatch.setattr(reminders, "speak", lines.append)
    return lines


def test_a_due_reminder_is_spoken_and_marked_done(clock, said):
    db.add_reminder("drink water", clock() - timedelta(seconds=30))
    reminders.check_once()
    assert said == ["Reminder: drink water"]
    assert db.get_pending_reminders() == []


def test_a_reminder_is_never_spoken_twice(clock, said):
    db.add_reminder("drink water", clock() - timedelta(seconds=30))
    reminders.check_once()
    reminders.check_once()
    assert said == ["Reminder: drink water"]


def test_future_reminders_are_left_alone(clock, said):
    db.add_reminder("later", clock() + timedelta(minutes=5))
    reminders.check_once()
    assert said == []
    assert len(db.get_pending_reminders()) == 1


def test_a_reminder_becomes_due_as_time_passes(clock, said):
    db.add_reminder("soon", clock() + timedelta(minutes=5))
    reminders.check_once()
    clock.advance(minutes=5)
    reminders.check_once()
    assert said == ["Reminder: soon"]


def test_reminders_missed_while_the_app_was_closed_are_announced_as_missed(clock, said):
    db.add_reminder("old one", clock() - timedelta(minutes=30))
    reminders.check_once()
    assert said == ["You missed a reminder: old one"]


def test_a_reminder_exactly_at_the_limit_still_counts_as_on_time(clock, said):
    db.add_reminder("borderline", clock() - reminders.MISSED_AFTER)
    reminders.check_once()
    assert said == ["Reminder: borderline"]


def test_several_due_reminders_are_spoken_in_order(clock, said):
    db.add_reminder("second", clock() - timedelta(seconds=10))
    db.add_reminder("first", clock() - timedelta(seconds=50))
    reminders.check_once()
    assert said == ["Reminder: first", "Reminder: second"]


def test_a_reminder_is_marked_done_even_if_speaking_fails(clock, monkeypatch):
    def broken(text):
        raise OSError("no sound card")

    monkeypatch.setattr(reminders, "speak", broken)
    db.add_reminder("drink water", clock() - timedelta(seconds=30))
    with pytest.raises(OSError):
        reminders.check_once()
    assert db.get_pending_reminders() == []          # so it can never repeat in a loop


class StopLoop(Exception):
    pass


def test_the_loop_survives_an_error_and_logs_it(monkeypatch, caplog):
    def broken():
        raise RuntimeError("database is locked")

    def stop_after_first_round(seconds):
        raise StopLoop

    monkeypatch.setattr(reminders, "check_once", broken)
    monkeypatch.setattr(reminders.time, "sleep", stop_after_first_round)
    with pytest.raises(StopLoop):
        reminders._loop()                              # the error did not end the loop: it reached sleep()
    assert "Reminder checker error" in caplog.text
    assert "database is locked" in caplog.text


def test_the_checker_runs_in_a_background_thread_that_ends_with_the_app(monkeypatch):
    started = []

    class FakeThread:
        def __init__(self, target, daemon):
            self.target, self.daemon = target, daemon

        def start(self):
            started.append(self)

    monkeypatch.setattr(reminders.threading, "Thread", FakeThread)
    reminders.start_reminder_checker()
    assert len(started) == 1
    assert started[0].daemon is True
    assert started[0].target is reminders._loop
