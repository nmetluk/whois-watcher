"""Closed privacy projection and historical v1 reader bounds, independent of write limits."""

import json
import re
from datetime import UTC, datetime
from typing import Generic, Literal, TypedDict, TypeVar, cast

from pydantic import BaseModel, ConfigDict, Field, JsonValue, field_validator, model_validator

from src.config.limits import Limits
from src.domain_history.vocabulary import (
    KINDS,
    V1_ARRAY_ITEMS,
    V1_MAX_BYTES,
    V1_STRING_BYTES,
    Subsystem,
)


class ClosedModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, populate_by_name=True)


class MXValue(ClosedModel):
    host: str
    priority: int = Field(ge=0, le=65535)


class Values(ClosedModel):
    expires_at: str | None = None
    registrar: str | None = None
    name_servers: list[str] | None = None
    status: list[str] | None = None
    is_redacted: bool | None = None
    a_records: list[str] | None = None
    aaaa_records: list[str] | None = None
    ns_records: list[str] | None = None
    asn_set: list[int] | None = None
    is_reachable: bool | None = None
    resolution_state: Literal["resolved", "mx_only", "no_dns", "error"] | None = None
    ns_mismatch_active: bool | None = None
    not_after: str | None = None
    issuer_cn: str | None = None
    issuer_o: str | None = None
    mx_records: list[MXValue] | None = None
    spf_mode: (
        Literal["fail", "softfail", "neutral", "pass", "none", "permerror", "temperror"] | None
    ) = None
    spf_is_multiple: bool | None = None
    dmarc_policy: Literal["none", "quarantine", "reject"] | None = None
    dmarc_subpolicy: Literal["none", "quarantine", "reject"] | None = None
    dmarc_pct: int | None = Field(default=None, ge=0, le=100)
    dkim_selectors: list[str] | None = None

    @field_validator("expires_at", "not_after")
    @classmethod
    def dates(cls, value: str | None) -> str | None:
        if value is not None:
            if not re.fullmatch(
                r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|\+00:00)", value
            ):
                raise ValueError("history_date")
            datetime.fromisoformat(value.replace("Z", "+00:00"))
        return value


class Context(ClosedModel):
    changed_keys: list[Literal["issuer", "not_after"]] | None = None
    ns_unchanged: bool | None = None
    old_ns: list[str] | None = None
    new_ns: list[str] | None = None
    whois_ns: list[str] | None = None
    error_code: (
        Literal[
            "partial",
            "unknown_error",
            "invalid_domain",
            "nxdomain",
            "no_records",
            "timeout",
            "servfail",
            "resolver_unreachable",
            "disabled",
            "internal_error",
            "dns_unreachable",
            "dns_error",
            "parser_error",
            "parse_error",
            "network_error",
            "connection_refused",
            "connection_timeout",
            "tls_handshake_failed",
            "no_https",
            "invalid_certificate",
            "not_found",
            "rate_limited",
            "unavailable",
            "unsupported_tld",
        ]
        | None
    ) = None
    incomplete: bool | None = None
    content_changed: bool | None = None
    values_not_stored: bool | None = None
    legacy_type: (
        Literal[
            "expires_at",
            "registrar",
            "ns",
            "status",
            "registrant",
            "registrant_privacy_hidden",
            "registrant_privacy_revealed",
            "a_changed",
            "aaaa_changed",
            "ns_changed",
            "ns_mismatch_detected",
            "ns_mismatch_resolved",
            "became_unreachable",
            "became_reachable",
            "issuer_changed",
            "not_after_changed",
            "mx_changed",
            "spf_changed",
            "dmarc_changed",
            "dkim_changed",
        ]
        | None
    ) = None

    @field_validator("changed_keys")
    @classmethod
    def change_identity(
        cls, value: list[Literal["issuer", "not_after"]] | None
    ) -> list[Literal["issuer", "not_after"]] | None:
        if value is not None and (not value or len(set(value)) != len(value)):
            raise ValueError("history_ssl_change_identity")
        return value


M = TypeVar("M", Values, Context)
META_KEYS = (
    frozenset(Values.model_fields)
    | frozenset(Context.model_fields)
    | {"registrant_identity", "spf_content"}
)


class Snapshot(ClosedModel, Generic[M]):
    values: M
    complete: bool
    omitted_items: dict[str, int] = Field(alias="omittedItems")
    truncated: list[str]
    unavailable: list[str]

    @model_validator(mode="after")
    def completeness(self) -> "Snapshot[M]":
        metadata = set(self.omitted_items) | set(self.truncated) | set(self.unavailable)
        if not metadata <= META_KEYS or self.complete != (not metadata):
            raise ValueError("history_completeness")
        if any(
            not isinstance(n, int) or isinstance(n, bool) or n < 0
            for n in self.omitted_items.values()
        ):
            raise ValueError("history_omitted_count")
        if len(set(self.truncated)) != len(self.truncated) or len(set(self.unavailable)) != len(
            self.unavailable
        ):
            raise ValueError("history_metadata_duplicate")
        return self


class Payload(ClosedModel):
    schema_version: int = Field(alias="schemaVersion")
    old: Snapshot[Values]
    new: Snapshot[Values]
    context: Snapshot[Context]

    @field_validator("schema_version", mode="before")
    @classmethod
    def version(cls, value: object) -> int:
        if not isinstance(value, int) or isinstance(value, bool) or value != 1:
            raise ValueError("history_version")
        return value


ALLOWED: dict[Subsystem, frozenset[str]] = {
    "whois": frozenset(("expires_at", "registrar", "name_servers", "status", "is_redacted")),
    "dns": frozenset(
        (
            "a_records",
            "aaaa_records",
            "ns_records",
            "asn_set",
            "is_reachable",
            "resolution_state",
            "ns_mismatch_active",
        )
    ),
    "ssl": frozenset(("not_after", "issuer_cn", "issuer_o", "is_reachable")),
    "email": frozenset(
        (
            "mx_records",
            "spf_mode",
            "spf_is_multiple",
            "dmarc_policy",
            "dmarc_subpolicy",
            "dmarc_pct",
            "dkim_selectors",
            "is_reachable",
        )
    ),
}


def encoded(model: BaseModel) -> bytes:
    return json.dumps(
        model.model_dump(mode="json", by_alias=True, exclude_unset=True),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def _check_values(value: JsonValue) -> None:
    if isinstance(value, str):
        if len(value.encode("utf-8")) > V1_STRING_BYTES:
            raise ValueError("history_string_bound")
    elif isinstance(value, list):
        if len(value) > V1_ARRAY_ITEMS:
            raise ValueError("history_array_bound")
        for item in value:
            _check_values(item)
    elif isinstance(value, dict):
        for item in value.values():
            _check_values(item)


def read_payload(raw: object, subsystem: Subsystem, kind: str) -> Payload:
    """Never apply current (possibly lower) write limits to a stored v1 snapshot."""
    payload = Payload.model_validate(raw)
    if kind not in KINDS[subsystem] or len(encoded(payload)) > V1_MAX_BYTES:
        raise ValueError("history_payload_bound")
    for snapshot in (payload.old, payload.new):
        if not snapshot.values.model_fields_set <= ALLOWED[subsystem]:
            raise ValueError("history_field_scope")
    for checked in (payload.old, payload.new, payload.context):
        _check_values(cast(JsonValue, checked.values.model_dump(mode="json", exclude_unset=True)))
    return payload


def _clip(value: JsonValue, limits: Limits) -> tuple[JsonValue, bool, int]:
    if isinstance(value, str):
        raw = value.encode("utf-8")
        return (
            raw[: limits.history_snapshot_string_bytes].decode("utf-8", "ignore"),
            len(raw) > limits.history_snapshot_string_bytes,
            0,
        )
    if isinstance(value, list):
        clipped: list[JsonValue] = []
        changed = len(value) > limits.history_snapshot_array_items
        for item in value[: limits.history_snapshot_array_items]:
            projected, cut, _ = _clip(item, limits)
            clipped.append(projected)
            changed |= cut
        return clipped, changed, max(0, len(value) - len(clipped))
    if isinstance(value, dict):
        result: dict[str, JsonValue] = {}
        changed = False
        for key, item in value.items():
            result[key], cut, _ = _clip(item, limits)
            changed |= cut
        return result, changed, 0
    return value, False, 0


class SnapshotWire(TypedDict):
    values: dict[str, JsonValue]
    complete: bool
    omittedItems: dict[str, int]
    truncated: list[str]
    unavailable: list[str]


class PayloadWire(TypedDict):
    schemaVersion: int
    old: SnapshotWire
    new: SnapshotWire
    context: SnapshotWire


def _snapshot(values: M, unavailable: list[str]) -> Snapshot[M]:
    if isinstance(values, Values):
        return Snapshot[Values](
            values=values,
            complete=not unavailable,
            omitted_items={},
            truncated=[],
            unavailable=unavailable,
        )
    return Snapshot[Context](
        values=values,
        complete=not unavailable,
        omitted_items={},
        truncated=[],
        unavailable=unavailable,
    )


def project(
    subsystem: Subsystem,
    kind: str,
    old: Values,
    new: Values,
    context: Context,
    limits: Limits,
    *,
    hidden: tuple[str, ...] = (),
) -> Payload:
    """Reserve omission markers, then admit whole typed fields in fixed schema order."""
    old_raw = cast(dict[str, JsonValue], old.model_dump(mode="json", exclude_unset=True))
    new_raw = cast(dict[str, JsonValue], new.model_dump(mode="json", exclude_unset=True))
    ctx_raw = cast(dict[str, JsonValue], context.model_dump(mode="json", exclude_unset=True))
    payload = Payload(
        schema_version=1,
        old=_snapshot(Values(), sorted(set(old_raw) | set(hidden))),
        new=_snapshot(Values(), sorted(set(new_raw) | set(hidden))),
        context=_snapshot(Context(), list(ctx_raw)),
    )
    if len(encoded(payload)) > limits.history_snapshot_max_bytes:
        raise ValueError("history_snapshot_budget")
    # Decision facts are fixed closed metadata, not display values. Admit them
    # BEFORE snapshots and never truncate/omit them to make room for a record.
    controls = {
        key: value
        for key, value in ctx_raw.items()
        if key in {"ns_unchanged", "changed_keys", "legacy_type"}
    }
    groups: tuple[tuple[Literal["old", "new", "context"], dict[str, JsonValue]], ...] = (
        ("context", controls),
        ("context", {key: value for key, value in ctx_raw.items() if key in {"new_ns", "old_ns"}}),
        ("old", old_raw),
        ("new", new_raw),
        (
            "context",
            {
                key: value
                for key, value in ctx_raw.items()
                if key not in controls and key not in {"new_ns", "old_ns"}
            },
        ),
    )
    for group, raw in groups:
        for key, item in raw.items():
            # This is our validated model's serialization, not unchecked input.
            # Revalidation below enforces the concrete Values/Context schema.
            candidate = cast(
                PayloadWire, payload.model_dump(mode="json", by_alias=True, exclude_unset=True)
            )
            snapshot = candidate[group]
            control = group == "context" and key in controls
            projected, changed, omitted = (item, False, 0) if control else _clip(item, limits)
            # Dates/enums are atomic typed values; a clipped prefix is neither
            # a valid observation nor an allowed vocabulary member.
            if (
                key
                in {
                    "expires_at",
                    "not_after",
                    "resolution_state",
                    "spf_mode",
                    "dmarc_policy",
                    "dmarc_subpolicy",
                    "error_code",
                    "legacy_type",
                }
                and changed
            ):
                continue
            snapshot["values"][key] = projected
            snapshot["unavailable"].remove(key)
            if changed:
                snapshot["truncated"].append(key)
            if omitted:
                snapshot["omittedItems"][key] = omitted
            snapshot["complete"] = not (
                snapshot["unavailable"] or snapshot["truncated"] or snapshot["omittedItems"]
            )
            validated = Payload.model_validate(candidate)
            if len(encoded(validated)) <= limits.history_snapshot_max_bytes:
                payload = validated
            elif control:
                raise ValueError("history_control_budget")
    return read_payload(
        payload.model_dump(mode="json", by_alias=True, exclude_unset=True), subsystem, kind
    )


def iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("history_naive_date")
    return value.astimezone(UTC).isoformat()
