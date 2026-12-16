"""Structured logging and PII masking utilities."""

import logging
import re
from typing import Any

EMAIL_RE = re.compile(r"([a-zA-Z0-9_.+-]{1,2})[a-zA-Z0-9_.+-]*(@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)")
PHONE_RE = re.compile(r"(\+?\d[\d\s\-()]{5,}\d)")


def mask_email(value: str | None) -> str | None:
    """Mask local part of an email address for audit logs and application logs."""
    if not value:
        return value
    return EMAIL_RE.sub(r"\1***\2", value)


def mask_phone(value: str | None) -> str | None:
    """Mask middle digits of a phone number while keeping last 2-4 digits for traceability."""
    if not value:
        return value

    def _repl(match: re.Match[str]) -> str:
        raw = match.group(1)
        digits = re.sub(r"\D", "", raw)
        if len(digits) <= 4:
            return "***"
        return f"{'*' * (len(digits) - 3)}{digits[-3:]}"

    return PHONE_RE.sub(_repl, value)


def mask_text_pii(text: str | None) -> str | None:
    """Mask inline emails and phone numbers inside free-form text."""
    if not text:
        return text
    return mask_phone(mask_email(text))


def mask_pii_in_dict(data: Any) -> Any:
    """Recursively mask sensitive PII fields (email, phone) in dictionaries and lists."""
    if isinstance(data, dict):
        masked: dict[str, Any] = {}
        for key, val in data.items():
            lowered = str(key).lower()
            if lowered in {"email", "contact_email"} and isinstance(val, str):
                masked[key] = mask_email(val)
            elif lowered in {"phone", "mobile", "contact_phone"} and isinstance(val, str):
                masked[key] = mask_phone(val)
            elif lowered in {"api_key", "authorization", "token", "secret"}:
                masked[key] = "***REDACTED***"
            elif isinstance(val, str):
                masked[key] = mask_text_pii(val)
            else:
                masked[key] = mask_pii_in_dict(val)
        return masked
    if isinstance(data, list):
        return [mask_pii_in_dict(item) for item in data]
    if isinstance(data, str):
        return mask_text_pii(data)
    return data


def get_logger(name: str) -> logging.Logger:
    """Return configured logger with consistent structured formatting."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger
