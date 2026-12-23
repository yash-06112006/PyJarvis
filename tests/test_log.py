"""Tests for the logging setup."""
import logging
import sys
import threading

import pytest

from jarvis import log as jarvis_log


@pytest.fixture
def logging_in_tmp(tmp_path, monkeypatch):
    """Runs setup_logging with files in a temporary folder, then undoes everything."""
    monkeypatch.setattr(jarvis_log, "LOG_DIR", tmp_path / "logs")
    monkeypatch.setattr(jarvis_log, "LOG_FILE", tmp_path / "logs" / "pyjarvis.log")
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)               # restored after the test
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    logger = logging.getLogger("jarvis")
    before = list(logger.handlers)
    level = logger.level
    yield jarvis_log
    for handler in list(logger.handlers):
        if handler not in before:
            handler.close()                       # Windows cannot delete a file that is still open
            logger.removeHandler(handler)
    logger.setLevel(level)


def flush(logger):
    for handler in logger.handlers:
        handler.flush()


def test_setup_creates_the_log_folder_and_file(logging_in_tmp):
    logging_in_tmp.setup_logging()
    assert logging_in_tmp.LOG_DIR.is_dir()
    assert logging_in_tmp.LOG_FILE.exists()


def test_messages_are_written_to_the_file_with_time_level_and_source(logging_in_tmp):
    logger = logging_in_tmp.setup_logging()
    logging.getLogger("jarvis.demo").info("hello from the test")
    flush(logger)
    text = logging_in_tmp.LOG_FILE.read_text(encoding="utf-8")
    assert "hello from the test" in text
    assert "INFO" in text and "jarvis.demo" in text
    assert "Logging started" in text


def test_the_terminal_only_shows_warnings_and_errors(logging_in_tmp, capsys):
    logging_in_tmp.setup_logging()
    logging.getLogger("jarvis.demo").info("quiet detail")
    logging.getLogger("jarvis.demo").warning("something to notice")
    shown = capsys.readouterr().err
    assert "something to notice" in shown
    assert "quiet detail" not in shown


def test_the_file_keeps_the_details_that_the_terminal_hides(logging_in_tmp):
    logger = logging_in_tmp.setup_logging()
    logging.getLogger("jarvis.demo").info("quiet detail")
    flush(logger)
    assert "quiet detail" in logging_in_tmp.LOG_FILE.read_text(encoding="utf-8")


def test_running_setup_twice_does_not_double_the_lines(logging_in_tmp):
    logger = logging_in_tmp.setup_logging()
    handlers = len(logger.handlers)
    logging_in_tmp.setup_logging()
    assert len(logger.handlers) == handlers
    logging.getLogger("jarvis.demo").info("only once please")
    flush(logger)
    assert logging_in_tmp.LOG_FILE.read_text(encoding="utf-8").count("only once please") == 1


def test_the_log_file_is_rotated_so_it_cannot_grow_forever(logging_in_tmp):
    logger = logging_in_tmp.setup_logging()
    rotating = [h for h in logger.handlers if hasattr(h, "maxBytes")][0]
    assert rotating.maxBytes == 500_000
    assert rotating.backupCount == 3


def test_a_crash_in_a_background_thread_is_written_to_the_log(logging_in_tmp):
    logger = logging_in_tmp.setup_logging()

    def crash():
        raise KeyError("thread problem")

    thread = threading.Thread(target=crash, name="test-worker")
    thread.start()
    thread.join()
    flush(logger)
    text = logging_in_tmp.LOG_FILE.read_text(encoding="utf-8")
    assert "Uncaught error in thread test-worker" in text
    assert "KeyError" in text and "thread problem" in text


def test_a_crash_in_the_main_program_is_written_to_the_log(logging_in_tmp):
    logger = logging_in_tmp.setup_logging()
    try:
        raise ValueError("main problem")
    except ValueError:
        sys.excepthook(*sys.exc_info())
    flush(logger)
    text = logging_in_tmp.LOG_FILE.read_text(encoding="utf-8")
    assert "Uncaught error" in text and "main problem" in text
