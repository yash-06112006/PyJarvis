"""Tests for the demo data script and the PYJARVIS_DB setting."""
import os
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

from jarvis import database as db
from scripts import seed_demo_data

ROOT = Path(__file__).resolve().parent.parent


def test_the_samples_are_added_to_an_empty_database(clock):
    assert seed_demo_data.seed() is True
    assert len(db.get_notes()) == 3
    assert [t["task"] for t in db.get_todos()] == seed_demo_data.SAMPLE_TASKS
    assert [t["task"] for t in db.get_todos(include_done=True) if t["done"]] == seed_demo_data.SAMPLE_DONE_TASKS
    assert len(db.get_pending_reminders()) == 3


def test_the_sample_reminders_are_always_in_the_future(clock):
    seed_demo_data.seed()
    assert db.get_due_reminders() == []
    times = [r["remind_at"] for r in db.get_pending_reminders()]
    assert times == ["2026-12-21 14:55:00", "2026-12-22 10:00:00", "2026-12-23 17:00:00"]


def test_existing_data_is_never_touched(clock):
    db.add_note("my real note")
    assert seed_demo_data.seed() is False
    assert [n["text"] for n in db.get_notes()] == ["my real note"]


def test_force_adds_the_samples_anyway(clock):
    db.add_note("my real note")
    assert seed_demo_data.seed(force=True) is True
    assert len(db.get_notes()) == 4


def test_running_it_twice_does_not_duplicate(clock):
    seed_demo_data.seed()
    seed_demo_data.seed()
    assert len(db.get_notes()) == 3


# ---------- The PYJARVIS_DB setting (checked in a fresh program, because it is read at start-up) ----------

def database_path_with(value):
    env = {k: v for k, v in os.environ.items() if k != "PYJARVIS_DB"}
    if value is not None:
        env["PYJARVIS_DB"] = value
    code = "from jarvis import database; print(database.DB_PATH)"
    result = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, check=True)
    return Path(result.stdout.strip())


def test_the_default_database_is_pyjarvis_db_in_the_project_folder():
    assert database_path_with(None) == ROOT / "pyjarvis.db"


def test_a_relative_database_name_is_placed_in_the_project_folder():
    assert database_path_with("demo.db") == ROOT / "demo.db"


def test_an_absolute_database_path_is_used_as_it_is(tmp_path):
    assert database_path_with(str(tmp_path / "elsewhere.db")) == tmp_path / "elsewhere.db"
