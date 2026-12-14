"""Read-only owned history and explicit bounded CSV parts, using the same scoped feed."""

import asyncio
import csv
import io
import json
from collections.abc import Mapping
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from src.config.limits import Limits
from src.db.repositories.domain_history import DomainHistoryRepository, subsystem_value
from src.domain_history.reads import (
    HistoryQuery,
    ItemDTO,
    PageDTO,
    PartCursor,
    cursor_for,
    decode,
    encode,
    item_dto,
    part_window,
    positive,
)
from src.domain_history.snapshots import iso
from src.domain_history.vocabulary import EXPORT_CHUNK
from src.services.csv_io import _safe_text
from src.utils.database_ids import parse_id
from src.utils.idn import from_punycode


class HistoryNotFoundError(Exception):
    pass


class HistoryExportTooLargeError(Exception):
    pass


class HistoryStoredDataError(Exception):
    pass


async def page(
    session: AsyncSession, user_id: int, domain_id: int, query: HistoryQuery, limits: Limits
) -> PageDTO:
    repo = DomainHistoryRepository(session)
    sub = await repo.owned_subscription(user_id, domain_id)
    if sub is None:
        raise HistoryNotFoundError
    window = await repo.window(limits)
    rows = await repo.page(
        user_id,
        domain_id,
        window,
        limit=query.limit + 1,
        subsystem=query.subsystem,
        before=query.before,
    )
    delivered = rows[: query.limit]
    return PageDTO(
        as_of=window.as_of,
        retained_from=window.retained_from,
        retention_days=limits.history_retention_days,
        domain_id=domain_id,
        original=sub.domain,
        items=[item_dto(row) for row in delivered],
        next_cursor=encode(cursor_for(delivered[-1])) if len(rows) > query.limit else None,
    )


HEADER = (
    "version",
    "event_id",
    "recipient_id",
    "observation_id",
    "original",
    "target",
    "scope",
    "subsystem",
    "kind",
    "detected_at",
    "previous_observed_at",
    "recorded_at",
    "source",
    "old_json",
    "new_json",
    "context_json",
    "completeness",
    "queue_state",
    "delivery_state",
    "reason",
)


def _csv(cells: list[str] | tuple[str, ...]) -> bytes:
    output = io.StringIO(newline="")
    csv.writer(output).writerow([_safe_text(cell) for cell in cells])
    return output.getvalue().encode("utf-8")


def _json(value: object) -> str:
    return json.dumps(
        value, ensure_ascii=False, separators=(",", ":"), sort_keys=True, allow_nan=False
    )


def render_row(item: ItemDTO, original: str) -> bytes:
    return _csv(
        [
            str(item.version),
            item.event_id,
            item.id,
            item.observation_id,
            from_punycode(original),
            from_punycode(item.target),
            item.scope,
            item.subsystem,
            item.kind,
            iso(item.detected_at) or "",
            iso(item.previous_observed_at) or "",
            iso(item.recorded_at) or "",
            item.source,
            _json(item.old.model_dump(mode="json", by_alias=True, exclude_unset=True)),
            _json(item.new.model_dump(mode="json", by_alias=True, exclude_unset=True)),
            _json(item.context.model_dump(mode="json", by_alias=True, exclude_unset=True)),
            _json(item.completeness),
            item.queue_state,
            item.delivery_state,
            item.reason or "",
        ]
    )


@dataclass(frozen=True)
class HistoryExport:
    content: bytes
    filename: str
    has_more: bool
    next_cursor: str | None


async def export(
    session: AsyncSession, user_id: int, query: Mapping[str, str], limits: Limits
) -> HistoryExport:
    if not set(query) <= {"kind", "domainId", "subsystem", "partLimit", "partCursor"} or len(
        list(query)
    ) != len(set(query)):
        raise ValueError("history_export_query")
    if query.get("kind") != "history":
        raise ValueError("history_export_query")
    domain_id = parse_id(query.get("domainId", ""))
    if domain_id is None:
        raise ValueError("history_export_domain")
    subsystem = subsystem_value(query["subsystem"]) if "subsystem" in query else None
    partial = "partLimit" in query
    maximum = (
        positive(query["partLimit"], limits.history_export_records)
        if partial
        else limits.history_export_records
    )
    if "partCursor" in query and not partial:
        raise ValueError("history_export_query")
    cursor = (
        PartCursor.model_validate(decode(query["partCursor"])) if "partCursor" in query else None
    )
    # Parse all input before the first business read, then one per-file SQL snapshot.
    repo = DomainHistoryRepository(session)
    await repo.export_snapshot()
    sub = await repo.owned_subscription(user_id, domain_id)
    if sub is None:
        raise HistoryNotFoundError
    window = await repo.window(limits)
    if cursor is not None:
        window = part_window(cursor, window, domain_id, subsystem)
    upper = cursor.upper if cursor is not None else None
    last = cursor.last if cursor is not None else None
    content = bytearray(b"\xef\xbb\xbf" + _csv(HEADER))
    if len(content) > limits.history_export_bytes:
        raise HistoryExportTooLargeError
    delivered = 0
    more = False
    while True:
        count = min(EXPORT_CHUNK, maximum - delivered + 1)
        rows = await repo.page(
            user_id,
            domain_id,
            window,
            limit=count,
            subsystem=subsystem,
            before=last.key() if last else None,
            upper=upper.key() if upper else None,
        )
        if not rows:
            break
        if upper is None:
            upper = cursor_for(rows[0])
        for row in rows:
            if delivered == maximum:
                more = True
                break
            try:
                rendered = await asyncio.to_thread(render_row, item_dto(row), sub.domain)
            except ValueError:
                raise HistoryStoredDataError from None
            if len(content) + len(rendered) > limits.history_export_bytes:
                more = True
                break
            content.extend(rendered)
            delivered += 1
            last = cursor_for(row)
        if more or len(rows) < count:
            break
    if more and (not partial or not delivered):
        raise HistoryExportTooLargeError
    next_cursor = None
    if more:
        assert last is not None and upper is not None
        next_cursor = encode(
            PartCursor(
                version=1,
                domain_id=domain_id,
                subsystem=subsystem,
                as_of=iso(window.as_of) or "",
                retained_from=iso(window.retained_from) or "",
                upper=upper,
                last=last,
            )
        )
    return HistoryExport(
        bytes(content), f"history_{domain_id}{'_part' if partial else ''}.csv", more, next_cursor
    )
