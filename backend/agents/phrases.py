from __future__ import annotations

import re


def contains_phrase(message: str, phrases: set[str] | tuple[str, ...]) -> bool:
    """Return True when a phrase appears as words, not as a substring."""
    normalized = re.sub(r"\s+", " ", message.lower()).strip()
    return any(
        re.search(rf"(?<!\w){re.escape(phrase.lower())}(?!\w)", normalized)
        for phrase in phrases
    )
