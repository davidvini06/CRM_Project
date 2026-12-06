"""Настройка логирования: формат, уровень из LOG_LEVEL, логи uvicorn не трогаем."""

import logging
import logging.config

import pytest
from pydantic import ValidationError

from config import Settings
from logging_config import LOG_FORMAT, setup_logging


@pytest.fixture
def root_logger():
    """Восстанавливаем корневой логгер после теста, чтобы не влиять на остальные."""
    root = logging.getLogger()
    saved_level, saved_handlers = root.level, root.handlers[:]
    yield root
    root.setLevel(saved_level)
    root.handlers[:] = saved_handlers


def _our_handlers(root):
    return [h for h in root.handlers if getattr(h, "_crm_handler", False)]


def test_setup_logging_sets_level_and_format(root_logger):
    setup_logging("DEBUG")

    assert root_logger.level == logging.DEBUG
    handlers = _our_handlers(root_logger)
    assert len(handlers) == 1
    assert handlers[0].formatter._fmt == LOG_FORMAT


def test_log_line_has_time_level_and_logger_name(root_logger):
    setup_logging("INFO")
    formatter = _our_handlers(root_logger)[0].formatter
    record = logging.LogRecord("main", logging.WARNING, __file__, 1, "hello", None, None)

    line = formatter.format(record)

    assert "WARNING" in line
    assert "main" in line
    assert "hello" in line
    assert line[:4].isdigit()  # строка начинается с даты, например 2026-12-06


def test_setup_logging_is_idempotent(root_logger):
    setup_logging("INFO")
    setup_logging("WARNING")

    assert len(_our_handlers(root_logger)) == 1
    assert root_logger.level == logging.WARNING


def test_setup_logging_keeps_other_root_handlers(root_logger):
    other = logging.NullHandler()
    root_logger.addHandler(other)

    setup_logging("INFO")

    assert other in root_logger.handlers


def test_app_import_applies_logging_config():
    import main  # noqa: F401 — настройка применяется при импорте приложения

    assert len(_our_handlers(logging.getLogger())) == 1


def test_uvicorn_loggers_are_untouched(root_logger):
    from uvicorn.config import LOGGING_CONFIG

    logging.config.dictConfig(LOGGING_CONFIG)
    before = {
        name: (
            logging.getLogger(name).handlers[:],
            logging.getLogger(name).propagate,
            logging.getLogger(name).level,
        )
        for name in ("uvicorn", "uvicorn.error", "uvicorn.access")
    }

    setup_logging("DEBUG")

    for name, (handlers, propagate, level) in before.items():
        logger = logging.getLogger(name)
        assert logger.handlers == handlers, name
        assert logger.propagate == propagate, name
        assert logger.level == level, name


# ── настройка LOG_LEVEL ──


def _settings(**kw):
    return Settings(DATABASE_URL="sqlite://", SECRET_KEY="k" * 32, **kw)


def test_log_level_default_is_info(monkeypatch):
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    assert (
        Settings(DATABASE_URL="sqlite://", SECRET_KEY="k" * 32, _env_file=None).LOG_LEVEL == "INFO"
    )


def test_log_level_is_case_insensitive():
    assert _settings(LOG_LEVEL="debug").LOG_LEVEL == "DEBUG"


def test_invalid_log_level_is_rejected():
    with pytest.raises(ValidationError, match="LOG_LEVEL"):
        _settings(LOG_LEVEL="LOUD")
