"""Deployment URL prefix shared by routes, cookies and packaged assets."""

import re


def normalize_base_path(value: str) -> str:
    if value in ("", "/"):
        return ""
    if not re.fullmatch(r"/[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*/?", value):
        raise ValueError(
            "APP_BASE_PATH must be an absolute path of letters, digits, underscores or hyphens"
        )
    return value.rstrip("/")
