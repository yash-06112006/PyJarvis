"""Fills the database with sample notes, tasks and reminders, for screenshots and demos.

Use a separate database file so your own notes stay private. On Windows:

    set PYJARVIS_DB=demo.db
    python scripts/seed_demo_data.py
    python app.py

Nothing is added if the database already has data. Use --force to add the samples anyway.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # lets this script import the jarvis package

from jarvis import database as db  # noqa: E402
from jarvis.demo import SAMPLE_DONE_TASKS, SAMPLE_NOTES, SAMPLE_TASKS, seed  # noqa: E402,F401

if __name__ == "__main__":
    if seed(force="--force" in sys.argv):
        print(f"Sample data added to {db.DB_PATH}")
    else:
        print(f"{db.DB_PATH} already has data. Use --force to add the samples anyway.")
