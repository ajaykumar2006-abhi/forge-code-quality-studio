"""Small text helpers used to demonstrate FORGE's test automation."""

from __future__ import annotations

import os  # deliberately unused: Ruff flags this for the lint demo
import re
from collections.abc import Iterable, Sequence


def slugify(text: str) -> str:
    """Turn a title into a URL-friendly slug."""

    cleaned = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return cleaned


def word_count(text: str) -> int:
    return len(text.split())


def truncate(text: str, limit: int, suffix: str = "…") -> str:
    """Shorten ``text`` to at most ``limit`` characters, adding ``suffix``."""

    if limit < 0:
        raise ValueError("limit must be non-negative")
    if len(text) <= limit:
        return text
    if len(suffix) >= limit:
        return suffix[:limit]
    return text[: limit - len(suffix)] + suffix


def is_palindrome(text: str) -> bool:
    normalized = re.sub(r"[^a-z0-9]", "", text.lower())
    return normalized == normalized[::-1]


def chunk(items: Sequence[int] | Iterable[int], size: int) -> list[list[int]]:
    """Split ``items`` into lists of ``size`` (last one may be shorter)."""

    if size <= 0:
        raise ValueError("size must be positive")
    values = list(items)
    return [values[index : index + size] for index in range(0, len(values), size)]


def title_case(text: str) -> str:
    return " ".join(word[:1].upper() + word[1:].lower() for word in text.split())
