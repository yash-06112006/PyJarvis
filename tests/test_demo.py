"""Tests for the online demo's building blocks: private databases, the demo flag and the database switch."""
import threading

import pytest

from jarvis import database as db
from jarvis import demo


class FakeClock:
    def __init__(self):
        self.now = 1_000_000.0

    def __call__(self):
        return self.now

    def advance(self, hours=0, seconds=0):
        self.now += hours * 3600 + seconds


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def store(tmp_path, clock):
    return demo.VisitorStore(tmp_path / "visitors", clock=clock)


def counts(path):
    """How many notes, open tasks and reminders a visitor's database holds."""
    with db.use_database(path):
        return len(db.get_notes()), len(db.get_todos()), len(db.get_pending_reminders())


# ---------- Visitor ids ----------

def test_new_ids_are_valid_and_different(store):
    first, second = store.new_id(), store.new_id()
    assert store.is_valid_id(first) and store.is_valid_id(second)
    assert first != second


@pytest.mark.parametrize("bad", [
    None, 123, "", "short", "x" * 65, "../../etc/passwd", "has space in it 123456",
    "slash/in/the/middle12", "dot.dot.dot.dot.dot", "semi;colon;semi;colon;",
])
def test_unsafe_ids_are_rejected(store, bad):
    assert store.is_valid_id(bad) is False
    with pytest.raises(ValueError):
        store.path_for(bad)


def test_the_database_file_stays_inside_the_visitor_folder(store):
    path = store.path_for(store.new_id())
    assert path.parent == store.directory
    assert path.suffix == ".db"


# ---------- Creating and keeping databases ----------

def test_a_new_visitor_gets_a_database_with_sample_data(store):
    path = store.ensure(store.new_id())
    assert path.exists()
    assert counts(path) == (3, 3, 3)


def test_asking_again_gives_the_same_database_without_adding_samples_twice(store):
    visitor = store.new_id()
    assert store.ensure(visitor) == store.ensure(visitor)
    assert counts(store.path_for(visitor)) == (3, 3, 3)


def test_visitors_have_separate_data(store):
    first, second = store.ensure(store.new_id()), store.ensure(store.new_id())
    with db.use_database(first):
        db.add_note("only for the first visitor")
    assert counts(first)[0] == 4
    assert counts(second)[0] == 3


def test_two_requests_at_the_same_moment_create_the_database_once(store):
    visitor = store.new_id()
    threads = [threading.Thread(target=store.ensure, args=(visitor,)) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert counts(store.path_for(visitor)) == (3, 3, 3)


def test_the_folder_is_created_if_it_is_missing(tmp_path, clock):
    folder = tmp_path / "a" / "b" / "visitors"
    demo.VisitorStore(folder, clock=clock)
    assert folder.is_dir()


# ---------- Cleaning up ----------

def test_databases_older_than_the_limit_are_deleted_when_a_new_visitor_arrives(store, clock):
    old = store.ensure(store.new_id())
    clock.advance(hours=7)
    store.ensure(store.new_id())
    assert not old.exists()


def test_databases_within_the_limit_are_kept(store, clock):
    recent = store.ensure(store.new_id())
    clock.advance(hours=5)
    store.ensure(store.new_id())
    assert recent.exists()


def test_using_a_database_keeps_it_alive(store, clock):
    visitor = store.new_id()
    path = store.ensure(visitor)
    clock.advance(hours=5)
    store.ensure(visitor)                  # the visitor comes back after 5 hours
    clock.advance(hours=5)                 # 10 hours since creation, but only 5 since the last visit
    store.ensure(store.new_id())
    assert path.exists()


def test_the_number_of_databases_is_limited_and_the_oldest_go_first(tmp_path, clock):
    small = demo.VisitorStore(tmp_path / "v", max_visitors=3, clock=clock)
    paths = []
    for _ in range(5):
        paths.append(small.ensure(small.new_id()))
        clock.advance(seconds=10)
    existing = [p.exists() for p in paths]
    assert existing == [False, False, True, True, True]
    assert len(small.files()) == 3


def test_cleanup_can_be_called_on_its_own(store, clock):
    path = store.ensure(store.new_id())
    clock.advance(hours=7)
    store.cleanup()
    assert not path.exists()


def test_leftover_journal_files_are_deleted_with_their_database(store, clock):
    path = store.ensure(store.new_id())
    journal = path.with_name(path.name + "-journal")
    journal.write_text("leftover")
    clock.advance(hours=7)
    store.cleanup()
    assert not path.exists() and not journal.exists()


# ---------- The demo flag ----------

def test_the_demo_flag_is_off_by_default_and_can_be_switched_on_and_off():
    assert demo.is_active() is False
    token = demo.activate()
    assert demo.is_active() is True
    demo.deactivate(token)
    assert demo.is_active() is False


# ---------- Switching the database ----------

def test_use_database_sends_everything_to_the_other_file(tmp_path):
    other = tmp_path / "other.db"
    with db.use_database(other):
        db.init_db()
        db.add_note("in the other database")
    assert [n["text"] for n in db.get_notes()] == []                 # the normal one is untouched
    with db.use_database(other):
        assert [n["text"] for n in db.get_notes()] == ["in the other database"]


def test_the_normal_database_is_used_again_after_the_block(tmp_path):
    with db.use_database(tmp_path / "other.db"):
        pass
    db.add_note("normal")
    assert [n["text"] for n in db.get_notes()] == ["normal"]


def test_the_normal_database_is_used_again_after_an_error(tmp_path):
    with pytest.raises(RuntimeError):
        with db.use_database(tmp_path / "other.db"):
            raise RuntimeError("boom")
    db.add_note("normal")
    assert len(db.get_notes()) == 1


def test_blocks_can_be_nested(tmp_path):
    first, second = tmp_path / "first.db", tmp_path / "second.db"
    with db.use_database(first):
        db.init_db()
        with db.use_database(second):
            db.init_db()
            db.add_note("in second")
        db.add_note("in first")
    with db.use_database(first):
        assert [n["text"] for n in db.get_notes()] == ["in first"]
    with db.use_database(second):
        assert [n["text"] for n in db.get_notes()] == ["in second"]


def test_a_new_thread_does_not_inherit_the_switch(tmp_path):
    seen = []
    with db.use_database(tmp_path / "other.db"):
        db.init_db()
        db.add_note("other")
        thread = threading.Thread(target=lambda: seen.append(len(db.get_notes())))
        thread.start()
        thread.join()
    assert seen == [0]            # the thread used the normal (empty) database


def test_set_and_reset_database_work_as_a_pair(tmp_path):
    token = db.set_database(tmp_path / "other.db")
    db.init_db()
    db.add_note("other")
    db.reset_database(token)
    assert db.get_notes() == []
