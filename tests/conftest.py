"""Shared test setup. Every test gets its own empty database and settings file,
so the tests never touch your real notes, reminders or settings."""
from datetime import datetime, timedelta

import pytest

from jarvis import database as db
from jarvis import settings


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path, monkeypatch):
    """Point the database and settings at temporary files that are deleted after the test."""
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(settings, "SETTINGS_PATH", tmp_path / "settings.json")
    monkeypatch.setattr(settings, "_cache", None)
    db.init_db()


class Clock:
    """A fake clock, so tests about time give the same answer every day."""

    def __init__(self):
        self.current = datetime(2026, 12, 21, 14, 30, 0)  # a Monday afternoon

    def __call__(self):
        return self.current

    def advance(self, **kwargs):
        self.current += timedelta(**kwargs)


@pytest.fixture
def clock(monkeypatch):
    fake = Clock()
    monkeypatch.setattr(db, "now", fake)
    return fake