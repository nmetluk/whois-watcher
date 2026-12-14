"""Closed read DTO/query/cursor contracts; cursors never grant ownership."""

import base64
import binascii
import json
import re
from collections.abc import Mapping
from datetime import datetime
from typing import Literal, cast
from uuid import UUID

from pydantic import (
    AwareDatetime,
    ConfigDict,
    Field,
    JsonValue,
    field_serializer,
    field_validator,
    model_validator,
)
from pydantic.alias_generators import to_camel

from src.config.limits import Limits
from src.db.repositories.domain_history import (
    HistoryItem,
    HistoryKey,
    HistoryWindow,
    subsystem_value,
)
from src.domain_history.snapshots import ClosedModel, Context, Snapshot, Values, iso, read_payload
from src.domain_history.vocabulary import DELIVERY_STATES, QUEUE_STATES, REASONS, SOURCES, Subsystem


class DTO(ClosedModel):
    model_config = ConfigDict(
        strict=True, extra="forbid", populate_by_name=True, alias_generator=to_camel
    )

    @field_validator("version", mode="before", check_fields=False)
    @classmethod
    def strict_version(cls, value: object) -> int:
        if not isinstance(value, int) or isinstance(value, bool) or value != 1:
            raise ValueError("history_version")
        return value


class ItemDTO(DTO):
    id: str
    event_id: str
    observation_id: str
    version: Literal[1]
    subsystem: Subsystem
    kind: str
    target: str
    scope: Literal["original", "registrable"]
    detected_at: AwareDatetime
    previous_observed_at: AwareDatetime | None
    recorded_at: AwareDatetime
    source: str
    old: Snapshot[Values]
    new: Snapshot[Values]
    context: Snapshot[Context]
    completeness: bool
    queue_state: str
    delivery_state: str
    reason: str | None
    started_at: AwareDatetime | None
    finished_at: AwareDatetime | None
    accepted_at: AwareDatetime | None
    telegram_message_id: int | None
    error_code: str | None

    @field_serializer("old", "new", "context")
    def snapshot_wire(self, value: Snapshot[Values] | Snapshot[Context]) -> dict[str, JsonValue]:
        # Only explicitly captured fields, never Values' defaults from other subsystems.
        return cast(
            dict[str, JsonValue], value.model_dump(mode="json", by_alias=True, exclude_unset=True)
        )

    @model_validator(mode="after")
    def vocabulary(self) -> "ItemDTO":
        if (
            self.source not in SOURCES
            or self.queue_state not in QUEUE_STATES
            or self.delivery_state not in DELIVERY_STATES
            or self.reason is not None
            and self.reason not in REASONS
            or self.error_code is not None
            and self.error_code not in REASONS
        ):
            raise ValueError("history_vocabulary")
        for value in (self.id, self.event_id, self.observation_id):
            if str(UUID(value)) != value:
                raise ValueError("history_uuid")
        return self


class PageDTO(DTO):
    version: Literal[1] = 1
    as_of: AwareDatetime
    retained_from: AwareDatetime
    retention_days: int = Field(ge=1)
    domain_id: int = Field(ge=1)
    original: str
    coverage: Literal["no_backfill"] = "no_backfill"
    items: list[ItemDTO]
    next_cursor: str | None


def item_dto(item: HistoryItem) -> ItemDTO:
    recipient, event = item.recipient, item.event
    if event.schema_version != 1 or event.scope != (
        "registrable" if event.subsystem == "whois" else "original"
    ):
        raise ValueError("history_event_version_scope")
    if event.target_domain != (
        item.registrable_domain if event.subsystem == "whois" else item.original_domain
    ):
        raise ValueError("history_recipient_scope")
    payload = read_payload(event.payload, subsystem_value(event.subsystem), event.kind)
    return ItemDTO(
        id=str(recipient.id),
        event_id=str(event.id),
        observation_id=str(event.observation_id),
        version=1,
        subsystem=subsystem_value(event.subsystem),
        kind=event.kind,
        target=event.target_domain,
        scope="registrable" if event.subsystem == "whois" else "original",
        detected_at=event.detected_at,
        previous_observed_at=event.previous_observed_at,
        recorded_at=event.recorded_at,
        source=event.source_code,
        old=payload.old,
        new=payload.new,
        context=payload.context,
        completeness=all(s.complete for s in (payload.old, payload.new, payload.context)),
        queue_state=recipient.queue_state,
        delivery_state=recipient.delivery_state,
        reason=recipient.reason,
        started_at=recipient.started_at,
        finished_at=recipient.finished_at,
        accepted_at=recipient.accepted_at,
        telegram_message_id=recipient.telegram_message_id,
        error_code=recipient.error_code,
    )


class Cursor(DTO):
    # Opaque v1 cursor: compact closed keys leave room for every bigint/UTC value.
    version: Literal[1] = Field(alias="v")
    recorded_at: str = Field(alias="t")
    recipient_id: str = Field(alias="i")

    @model_validator(mode="after")
    def valid(self) -> "Cursor":
        self.key()
        return self

    def key(self) -> HistoryKey:
        parsed = parse_time(self.recorded_at)
        identity = UUID(self.recipient_id)
        if str(identity) != self.recipient_id:
            raise ValueError("history_cursor")
        return HistoryKey(parsed, identity)


class PartCursor(DTO):
    version: Literal[1] = Field(alias="v")
    domain_id: int = Field(ge=1, alias="d")
    subsystem: Subsystem | None = Field(alias="s")
    as_of: str = Field(alias="a")
    retained_from: str = Field(alias="r")
    upper: Cursor = Field(alias="u")
    last: Cursor = Field(alias="l")

    @model_validator(mode="after")
    def dates(self) -> "PartCursor":
        before, after = parse_time(self.retained_from), parse_time(self.as_of)
        upper, last = self.upper.key(), self.last.key()
        if not (before <= last.recorded_at <= upper.recorded_at <= after) or (
            last.recorded_at,
            last.recipient_id.int,
        ) > (upper.recorded_at, upper.recipient_id.int):
            raise ValueError("history_part_window")
        return self


def parse_time(value: str) -> datetime:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?\+00:00", value):
        raise ValueError("history_cursor_time")
    return datetime.fromisoformat(value)


def _pairs(items: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in items:
        if key in result:
            raise ValueError("history_cursor_duplicate")
        result[key] = value
    return result


def decode(value: str) -> object:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,512}", value):
        raise ValueError("history_cursor")
    try:
        raw = base64.b64decode(value + "=" * ((-len(value)) % 4), altchars=b"-_", validate=True)
        return json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_pairs,
            parse_constant=lambda _: (_ for _ in ()).throw(ValueError("history_cursor")),
        )
    except (binascii.Error, UnicodeError, json.JSONDecodeError):
        raise ValueError("history_cursor") from None


def encode(value: DTO) -> str:
    raw = value.model_dump_json(by_alias=True, exclude_unset=False).encode()
    result = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    if len(result) > 512:
        raise ValueError("history_cursor_bound")
    return result


def cursor_for(item: HistoryItem) -> Cursor:
    stamp = iso(item.recipient.recorded_at)
    assert stamp is not None
    return Cursor(version=1, recorded_at=stamp, recipient_id=str(item.recipient.id))


def positive(value: str, maximum: int) -> int:
    if not re.fullmatch(r"[1-9][0-9]{0,18}", value) or int(value) > maximum:
        raise ValueError("history_query")
    return int(value)


class HistoryQuery:
    def __init__(self, query: Mapping[str, str], limits: Limits):
        if not set(query) <= {"limit", "cursor", "subsystem"} or len(query) != len(set(query)):
            raise ValueError("history_query")
        self.limit = positive(
            query.get("limit", str(min(20, limits.history_page_max))), limits.history_page_max
        )
        self.subsystem = subsystem_value(query["subsystem"]) if "subsystem" in query else None
        self.before = (
            Cursor.model_validate(decode(query["cursor"])).key() if "cursor" in query else None
        )


def part_window(
    cursor: PartCursor, current: HistoryWindow, domain_id: int, subsystem: Subsystem | None
) -> HistoryWindow:
    if cursor.domain_id != domain_id or cursor.subsystem != subsystem:
        raise ValueError("history_part_binding")
    as_of = parse_time(cursor.as_of)
    retained = parse_time(cursor.retained_from)
    upper, last = cursor.upper.key(), cursor.last.key()
    if (
        retained > as_of
        or as_of > current.as_of
        or not (retained <= last.recorded_at <= upper.recorded_at <= as_of)
        or (last.recorded_at, last.recipient_id.int) > (upper.recorded_at, upper.recipient_id.int)
    ):
        raise ValueError("history_part_window")
    return HistoryWindow(as_of, max(retained, current.retained_from))
