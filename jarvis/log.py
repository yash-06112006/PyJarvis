"""Logging: writes a log file (logs/pyjarvis.log) so problems can be found later."""
import logging
import sys
import threading
from logging.handlers import RotatingFileHandler

from jarvis.config import BASE_DIR

LOG_DIR = BASE_DIR / "logs"
LOG_FILE = LOG_DIR / "pyjarvis.log"


def setup_logging():
    """Call once at startup. All modules log through logging.getLogger(__name__)."""
    logger = logging.getLogger("jarvis")
    if logger.handlers:
        return logger
    LOG_DIR.mkdir(exist_ok=True)
    logger.setLevel(logging.INFO)

    # The file keeps everything (INFO and above), and rotates so it never gets huge
    file_handler = RotatingFileHandler(LOG_FILE, maxBytes=500_000, backupCount=3, encoding="utf-8")
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
    )
    logger.addHandler(file_handler)

    # The terminal only shows warnings and errors
    console = logging.StreamHandler()
    console.setLevel(logging.WARNING)
    console.setFormatter(logging.Formatter("⚠️  %(levelname)s: %(message)s"))
    logger.addHandler(console)

    # Errors that nobody caught still end up in the log file
    def log_main_thread_error(exc_type, exc_value, exc_traceback):
        logger.critical("Uncaught error", exc_info=(exc_type, exc_value, exc_traceback))

    def log_thread_error(args):
        logger.critical(
            "Uncaught error in thread %s", args.thread.name,
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
        )

    sys.excepthook = log_main_thread_error
    threading.excepthook = log_thread_error

    logger.info("Logging started")
    return logger