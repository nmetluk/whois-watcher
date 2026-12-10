"""Strict shared bigint identifiers, checked before conversion or SQL binding."""

from typing import TypeGuard

MAX_ID = (1 << 63) - 1


def valid_id(value: object) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool) and 0 < value <= MAX_ID


def parse_id(value: str) -> int | None:
    """Decoded URL IDs are 1-19 ASCII decimal digits in the positive bigint range."""
    if not 1 <= len(value) <= 19 or not value.isascii() or not value.isdecimal():
        return None
    number = int(value)
    return number if valid_id(number) else None
