"""Domain logic for comments: pure validation, no I/O.

Kept free of any AWS/DynamoDB dependency so it can be unit tested in
isolation and reused by any handler (HTTP or WebSocket).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

NAME_MAX_LENGTH = 80
TEXT_MAX_LENGTH = 500
STARS_MIN = 1
STARS_MAX = 5


class CommentValidationError(ValueError):
    """Raised when comment input fails validation.

    Carries all violated field errors at once (not just the first one)
    so API callers can surface every problem in a single response.
    """

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("; ".join(errors))


@dataclass(frozen=True)
class Comment:
    comment_id: str
    name: str
    stars: int
    text: str
    created_at: str


def validate_comment_input(name: object, stars: object, text: object) -> tuple[str, int, str]:
    """Validate raw input and return normalized (name, stars, text).

    Raises CommentValidationError with all violations if input is invalid.
    """
    errors: list[str] = []

    clean_name = name.strip() if isinstance(name, str) else ""
    if not clean_name:
        errors.append("name is required")
    elif len(clean_name) > NAME_MAX_LENGTH:
        errors.append(f"name must be at most {NAME_MAX_LENGTH} characters")

    clean_stars = 0
    if isinstance(stars, bool) or not isinstance(stars, int):
        errors.append("stars must be an integer")
    else:
        clean_stars = stars
        if not (STARS_MIN <= clean_stars <= STARS_MAX):
            errors.append(f"stars must be between {STARS_MIN} and {STARS_MAX}")

    clean_text = text.strip() if isinstance(text, str) else ""
    if not clean_text:
        errors.append("text is required")
    elif len(clean_text) > TEXT_MAX_LENGTH:
        errors.append(f"text must be at most {TEXT_MAX_LENGTH} characters")

    if errors:
        raise CommentValidationError(errors)

    return clean_name, clean_stars, clean_text


def new_comment(name: object, stars: object, text: object) -> Comment:
    """Validate input and build a new Comment with generated id/timestamp."""
    clean_name, clean_stars, clean_text = validate_comment_input(name, stars, text)
    return Comment(
        comment_id=str(uuid.uuid4()),
        name=clean_name,
        stars=clean_stars,
        text=clean_text,
        created_at=datetime.now(UTC).isoformat(),
    )
