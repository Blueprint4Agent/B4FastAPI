"""Text constraints shared by request schemas and value objects."""

import unicodedata

NICKNAME_MIN_LENGTH = 2
NICKNAME_MAX_LENGTH = 50
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 24


def normalize_nickname(value: str) -> str:
    # Preserve control characters so the nickname policy can reject them.
    if any(char.isspace() and unicodedata.category(char) != "Zs" for char in value):
        return value
    return unicodedata.normalize("NFC", " ".join(value.split()))
