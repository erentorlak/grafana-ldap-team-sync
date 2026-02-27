import logging
import os
import random
import string
from datetime import datetime


def random_password(length=16):
    chars = string.ascii_letters + string.digits
    return "".join(random.choice(chars) for _ in range(length))


# ─── Shared Logging ──────────────────────────────────────────────────────────

class DryRunFormatter(logging.Formatter):
    """Prepends [SKIPPED] to 'mutate' logger messages when dry_run is True."""

    def __init__(self, fmt, datefmt=None, dry_run=False):
        super().__init__(fmt, datefmt)
        self.dry_run = dry_run

    def format(self, record):
        if self.dry_run and record.name == "mutate":
            record.msg = "[SKIPPED] " + str(record.msg)
        return super().format(record)


def setup_logger(log_prefix="sync", log_level="INFO", dry_run=False):
    """
    Configure root logger with console + file output.
    Log files are written to <script_dir>/logs/<prefix>_<timestamp>.log
    """
    logger = logging.getLogger()
    while logger.handlers:
        logger.handlers.pop()

    fmt = "%(asctime)s - %(levelname)5s - %(module)7s - %(message)s"
    formatter = DryRunFormatter(fmt, datefmt="%Y-%m-%d %H:%M:%S", dry_run=dry_run)
    logger.setLevel(logging.getLevelName(log_level))

    logger.addHandler(_console_handler(formatter))
    log_file = _file_handler(formatter, log_prefix)
    logger.info("Log file: %s", log_file)
    return logger


def _console_handler(formatter):
    h = logging.StreamHandler()
    h.setFormatter(formatter)
    return h


def _file_handler(formatter, prefix):
    script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    log_dir = os.path.join(script_dir, "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, f"{prefix}_{datetime.now():%Y-%m-%d_%H-%M-%S}.log")
    h = logging.FileHandler(log_file, encoding="utf-8")
    h.setFormatter(formatter)
    logging.getLogger().addHandler(h)
    return log_file
