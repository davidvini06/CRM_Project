import logging
import sys

LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def setup_logging(level: str) -> None:
    """Настраивает логи приложения: один обработчик на корневом логгере.

    Логгеры uvicorn ("uvicorn", "uvicorn.access") имеют свои обработчики и
    propagate=False, поэтому их вывод не дублируется и формат не меняется.
    Повторный вызов только меняет уровень — второй обработчик не добавляется.
    """
    root = logging.getLogger()
    root.setLevel(level)
    if any(getattr(h, "_crm_handler", False) for h in root.handlers):
        return
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter(LOG_FORMAT, DATE_FORMAT))
    handler._crm_handler = True  # метка, чтобы находить свой обработчик
    root.addHandler(handler)
