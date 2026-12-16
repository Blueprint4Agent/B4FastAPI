import logging
import sys
from pathlib import Path
from traceback import walk_tb

APP_LOGGER_NAME = "uvicorn.app"
access_logger = logging.getLogger("uvicorn.access")


def get_logger(name: str | None = None) -> logging.Logger:
    if not name:
        return logging.getLogger(APP_LOGGER_NAME)
    return logging.getLogger(f"{APP_LOGGER_NAME}.{name}")


_APP_DIR = Path(__file__).resolve().parents[1]
_REPORT_LEVELS = {
    "SESSION_CLEANUP_FAILED": logging.ERROR,
    "VERIFICATION_CLEANUP_FAILED": logging.ERROR,
    "PHOTO_CLEANUP_FAILED": logging.WARNING,
    "PHOTO_STORAGE_MISMATCH": logging.WARNING,
    "PHOTO_COMPENSATION_FAILED": logging.WARNING,
    "WELCOME_EMAIL_QUEUE_FAILED": logging.ERROR,
    "OUTBOX_WAKE_FAILED": logging.WARNING,
    "OUTBOX_DELIVERY_RETRY": logging.WARNING,
    "OUTBOX_DELIVERY_EXHAUSTED": logging.ERROR,
    "BILLING_RECONCILIATION_REQUIRED": logging.ERROR,
    "REALTIME_PUBLISH_FAILED": logging.WARNING,
    "REALTIME_DECODE_FAILED": logging.WARNING,
}


def error_location(exc: BaseException) -> str:
    """Find the deepest application frame without reading source, locals or exception text."""
    seen = set()
    location = ""
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        for frame, line in walk_tb(current.__traceback__):
            file = Path(frame.f_code.co_filename)
            if file.is_relative_to(_APP_DIR):
                location = f"{file.relative_to(_APP_DIR.parent)}:{line} {frame.f_code.co_name}"
        current = current.__cause__
    return location


def report_error(exc: Exception | None = None, *, code: str) -> None:
    """Report a contained failure. Never pass a propagated error or user data."""
    logger = get_logger("recovery")
    if code not in _REPORT_LEVELS:
        code = "INTERNAL_ERROR"
    location = ""
    detail = ""
    if logger.isEnabledFor(logging.DEBUG):
        location = error_location(exc) if exc is not None else ""
        if not location:
            caller = sys._getframe(1)
            file = Path(caller.f_code.co_filename)
            name = file.relative_to(_APP_DIR.parent) if file.is_relative_to(_APP_DIR) else file.name
            location = f"{name}:{caller.f_lineno} {caller.f_code.co_name}"
        detail = f" {location}"
        if exc is not None:
            detail += f" {type(exc).__name__}"
    logger.log(
        _REPORT_LEVELS.get(code, logging.ERROR),
        "%s%s",
        code,
        detail,
        extra={"error_code": code, "error_location": location},
        stacklevel=2,
    )
