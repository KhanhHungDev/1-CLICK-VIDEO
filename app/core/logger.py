"""Application logger writing to app/data/logs/studio.log with strict secret redaction."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from typing import Callable

from app.config import LOG_FILE_PATH, ensure_directories
from app.core.security import redact_sensitive_text


class SecretRedactingFilter(logging.Filter):
    """Ensure no API key or sensitive token ever reaches log files or UI handlers."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_sensitive_text(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {
                    k: redact_sensitive_text(str(v)) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
            elif isinstance(record.args, tuple):
                record.args = tuple(
                    redact_sensitive_text(a) if isinstance(a, str) else a
                    for a in record.args
                )
        return True


class CallbackLogHandler(logging.Handler):
    """Forwards formatted log lines to subscribed UI listeners."""

    def __init__(self) -> None:
        super().__init__()
        self._callbacks: list[Callable[[str, str], None]] = []

    def add_callback(self, fn: Callable[[str, str], None]) -> None:
        if fn not in self._callbacks:
            self._callbacks.append(fn)

    def remove_callback(self, fn: Callable[[str, str], None]) -> None:
        if fn in self._callbacks:
            self._callbacks.remove(fn)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = redact_sensitive_text(self.format(record))
            level = record.levelname
            for cb in list(self._callbacks):
                try:
                    cb(level, msg)
                except Exception:
                    pass
        except Exception:
            pass


_ui_handler = CallbackLogHandler()
_initialized = False


def get_logger(name: str = "studio") -> logging.Logger:
    """Return a configured logger that writes to app/data/logs/studio.log."""
    global _initialized
    ensure_directories()

    root_logger = logging.getLogger("studio")
    if not _initialized:
        root_logger.setLevel(logging.INFO)
        formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        redactor = SecretRedactingFilter()

        file_handler = RotatingFileHandler(
            LOG_FILE_PATH,
            maxBytes=5 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        file_handler.addFilter(redactor)
        root_logger.addHandler(file_handler)

        _ui_handler.setFormatter(formatter)
        _ui_handler.addFilter(redactor)
        root_logger.addHandler(_ui_handler)

        _initialized = True

    return logging.getLogger(f"studio.{name}" if name != "studio" else "studio")


def subscribe_ui_logs(callback: Callable[[str, str], None]) -> None:
    """Subscribe a UI callback(level, formatted_line) to receive live log updates."""
    get_logger()
    _ui_handler.add_callback(callback)


def unsubscribe_ui_logs(callback: Callable[[str, str], None]) -> None:
    _ui_handler.remove_callback(callback)
