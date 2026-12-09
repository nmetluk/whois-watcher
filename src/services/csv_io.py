"""Сервис экспорта и импорта CSV.

Используется ``/csv`` (экспорт списка пользователя) и ``/download`` (разбор
загруженного файла перед массовым импортом).

Принципы:

- Без сетевых вызовов и без записи в БД — здесь только генерация байтов и
  чистый парсинг текстовых файлов.
- Запись в БД, постановка фоновых задач — забота хэндлера ``/download``.
- Все домены внутри хранятся в punycode (ASCII). Конверсия в Unicode только
  на границе UI (экспорт CSV).
"""

from __future__ import annotations

import asyncio
import csv
import io
import logging
import threading
import unicodedata
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime

import idna

from src.bot.validators import is_valid_domain
from src.db.models import UserDomain, WhoisCache
from src.db.repositories import DomainRepository
from src.db.session import get_session
from src.utils.domains import registrable_domain
from src.utils.formatting import days_until
from src.utils.idn import from_punycode, normalize_domain

logger = logging.getLogger(__name__)

# UTF-8 BOM — открытие в Excel на Windows без перекодировки.
_BOM = "﻿"
_FIELD_LIMIT_LOCK = threading.Lock()
# Заголовки CSV для экспорта.
_CSV_HEADER: tuple[str, ...] = (
    "domain",
    "expires_at",
    "days_left",
    "registrar",
    "status",
    "notifications",
    "added_at",
    "note",
)


@dataclass(slots=True)
class ParsedFileResult:
    """Результат разбора пользовательского файла для ``/download``.

    ``valid_domains`` — нормализованные в punycode и дедуплицированные.
    Уникальность проверяется внутри файла; проверка против БД (
    ``already_tracked``) — забота вызывающей стороны.
    """

    valid_domains: list[str] = field(default_factory=list)
    invalid_lines: list[str] = field(default_factory=list)
    truncated: bool = False
    total_lines: int = 0
    total_records: int = 0
    duplicates_in_file: int = 0
    valid_positions: dict[str, int] = field(default_factory=dict)
    invalid_positions: list[int] = field(default_factory=list)
    error: str | None = None


# ---------------------------------------------------------------------------
# Экспорт
# ---------------------------------------------------------------------------


async def generate_user_csv(user_id: int) -> tuple[bytes, int]:
    """Сгенерировать CSV со всеми доменами пользователя.

    Возвращает пару ``(bytes, count)`` — содержимое файла (UTF-8 BOM,
    запятая, кавычки) и число строк (без заголовка).

    Колонки (``_CSV_HEADER``):

    - ``domain``         — Unicode (декодируем из punycode)
    - ``expires_at``     — ``YYYY-MM-DD`` или пусто
    - ``days_left``      — число или пусто
    - ``registrar``      — строка или пусто
    - ``status``         — через ``", "``
    - ``notifications``  — ``on``/``off`` (on если хотя бы один notify_* флаг)
    - ``added_at``       — ``YYYY-MM-DD HH:MM``
    - ``note``           — строка или пусто
    """
    async with get_session() as session:
        domain_repo = DomainRepository(session)
        rows = await domain_repo.iter_all_with_whois(user_id)

    return await asyncio.to_thread(render_user_csv, rows)


def render_user_csv(rows: Sequence[tuple[UserDomain, WhoisCache | None]]) -> tuple[bytes, int]:
    """Pure renderer shared by the authenticated HTTP attachment and /csv."""
    buffer = io.StringIO()
    buffer.write(_BOM)
    writer = csv.writer(
        buffer,
        dialect="excel",
        quoting=csv.QUOTE_MINIMAL,
        lineterminator="\n",
    )
    writer.writerow(_CSV_HEADER)

    now = datetime.now(tz=UTC)
    count = 0
    for ud, cache in rows:
        writer.writerow(_row_for(ud, cache, now=now))
        count += 1

    return buffer.getvalue().encode("utf-8"), count


def _safe_text(value: str) -> str:
    """Prefix untrusted cells; quoting alone cannot prevent spreadsheet formulas."""
    if value and (
        value[0] in "=+-@" or value[0].isspace() or unicodedata.category(value[0]).startswith("C")
    ):
        return "'" + value
    return value


def _row_for(ud: UserDomain, cache: WhoisCache | None, *, now: datetime) -> list[str]:
    expiry = cache.expires_at if cache is not None else None
    cells = [
        from_punycode(ud.domain),
        expiry.strftime("%Y-%m-%d") if expiry else "",
        str(days_until(expiry, now=now)) if expiry else "",
        (cache.registrar or "") if cache is not None else "",
        ", ".join(cache.status or []) if cache is not None else "",
        (
            "on"
            if any(
                (
                    ud.notify_expiry,
                    ud.notify_ns_change,
                    ud.notify_registrar_change,
                    ud.notify_status_change,
                )
            )
            else "off"
        ),
        ud.added_at.strftime("%Y-%m-%d %H:%M") if ud.added_at else "",
        ud.note or "",
    ]
    # days_left is a trusted numeric value, including legitimate negative days.
    return [cell if index == 2 else _safe_text(cell) for index, cell in enumerate(cells)]


# ---------------------------------------------------------------------------
# Импорт
# ---------------------------------------------------------------------------


def parse_domain_file(content: bytes, max_domains: int) -> ParsedFileResult:
    """Parse logical CSV records (first column only) or TXT lines, with a batch cap.

    Legacy /download keeps the first bounded records and its explicit truncated
    preview. HTTP import rejects truncated before opening a write transaction.
    """
    result = ParsedFileResult()
    if not content:
        return result
    text = _decode(content)
    if text is None:
        result.error = "invalid_encoding"
        return result
    if (
        content.startswith((b"%PDF-", b"PK\x03\x04", b"\x89PNG", b"\xff\xd8\xff", b"\x1f\x8b"))
        or "\0" in text
    ):
        result.error = "binary_file"
        return result
    with _FIELD_LIMIT_LOCK:
        csv.field_size_limit(max(csv.field_size_limit(), len(text)))
    first = next(
        (
            line.strip()
            for line in io.StringIO(text, newline="")
            if line.strip() and not line.lstrip().startswith("#")
        ),
        "",
    )
    delimiter = None
    quoted = False
    for char in first:
        if char == '"':
            quoted = not quoted
        elif not quoted and char in ",;\t":
            delimiter = char
            break
    csv_like = delimiter is not None or first.startswith('"')
    result.total_lines = (
        sum(1 for _ in io.StringIO(text, newline="")) if csv_like else len(text.splitlines())
    )
    if not csv_like and any((ord(c) < 32 and c not in "\t\r\n") or ord(c) == 127 for c in text):
        result.error = "binary_file"
        return result
    reader = (
        csv.reader(_csv_lines(text), delimiter=delimiter or ",", strict=True) if csv_like else None
    )
    records = reader if reader is not None else ([line] for line in text.splitlines())
    seen: set[str] = set()
    first_record = True
    position = 0
    next_position = 1
    try:
        for row in records:
            position = next_position if reader is not None else position + 1
            if reader is not None:
                next_position = reader.line_num + 1
            if not row or not any(cell.strip() for cell in row):
                continue
            token = row[0].strip()
            if token.startswith("#"):
                continue
            if first_record and token.lower() in {"domain", "domains", "host", "hostname"}:
                first_record = False
                continue
            first_record = False
            result.total_records += 1
            if result.total_records > max_domains:
                result.truncated = True
                break
            try:
                normalized = normalize_domain(token)
                valid = (
                    is_valid_domain(token)
                    and is_valid_domain(normalized)
                    and is_valid_domain(registrable_domain(normalized))
                )
            except (idna.IDNAError, ValueError, UnicodeError):
                valid = False
            if not valid:
                result.invalid_lines.append(token)
                result.invalid_positions.append(position)
                continue
            if normalized in seen:
                result.duplicates_in_file += 1
                continue
            seen.add(normalized)
            result.valid_domains.append(normalized)
            result.valid_positions[normalized] = position
    except csv.Error:
        result.error = "malformed_csv"
    return result


def _csv_lines(text: str) -> Iterator[str]:
    """Skip comment lines outside quoted records, keeping physical positions."""
    quoted = False
    # CSV recognizes CR/LF boundaries, not Unicode separators inside cells.
    for line in io.StringIO(text, newline=""):
        if not quoted and line.lstrip().startswith("#"):
            yield "\n"
            continue
        yield line
        if line.count('"') % 2:
            quoted = not quoted


def _decode(content: bytes) -> str | None:
    for encoding in ("utf-8-sig", "cp1251"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return None


__all__ = ["ParsedFileResult", "generate_user_csv", "parse_domain_file", "render_user_csv"]
