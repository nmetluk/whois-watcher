"""Shared, strict group field validation before any ORM mutation."""

from typing import Any

# Preserve imports used by existing callers; the implementation is shared with domain IDs.
from src.utils.database_ids import MAX_ID as MAX_ID
from src.utils.database_ids import valid_id as valid_id


def group_fields(payload: object, *, create: bool = False) -> dict[str, Any]:
    if not isinstance(payload, dict) or not payload:
        raise ValueError("expected a nonempty object")
    allowed = {"name", "color", "icon"} | ({"kind"} if create else set())
    if payload.keys() - allowed:
        raise ValueError("unknown or readonly group field")
    if create and "name" not in payload:
        raise ValueError("name required")
    result = dict(payload)
    if "name" in result:
        name = result["name"]
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
            raise ValueError("name must be 1-100 chars")
        result["name"] = name.strip()
    if "kind" in result and result["kind"] not in ("client", "personal"):
        raise ValueError("kind must be client or personal")
    if (
        "color" in result
        and result["color"] is not None
        and (
            not isinstance(result["color"], str)
            or result["color"] not in {f"a{i}" for i in range(8)}
        )
    ):
        raise ValueError("color must be a0..a7 or null")
    if (
        "icon" in result
        and result["icon"] is not None
        and (not isinstance(result["icon"], str) or len(result["icon"]) > 32)
    ):
        raise ValueError("icon must be <=32 chars or null")
    return result
