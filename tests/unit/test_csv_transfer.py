"""Real ORM/parser/CSV round trips and spreadsheet injection boundaries."""

import csv
import io
from datetime import UTC, datetime, timedelta

import pytest

from src.db.models import UserDomain, WhoisCache
from src.services.csv_io import _row_for, parse_domain_file, render_user_csv


@pytest.mark.parametrize("delimiter", [",", ";", "\t"])
@pytest.mark.parametrize("encoding", ["utf-8-sig", "cp1251"])
def test_quoted_multiline_first_column_only(delimiter, encoding):
    out = io.StringIO(newline="")
    writer = csv.writer(out, delimiter=delimiter)
    writer.writerow(["domain", "note"])
    writer.writerow(
        ["https://ПРИМЕР.РФ./x", 'note,comma;semi\tand\ninnocent.example.com\n"quoted"']
    )
    writer.writerow(["example.com", "more"])
    writer.writerow(["EXAMPLE.COM.", "duplicate"])
    parsed = parse_domain_file(out.getvalue().encode(encoding), 10)
    assert parsed.error is None
    assert parsed.valid_domains == ["xn--e1afmkfd.xn--p1ai", "example.com"]
    assert parsed.duplicates_in_file == 1 and parsed.total_records == 3
    assert "innocent.example.com" not in parsed.valid_domains
    assert parsed.valid_positions["xn--e1afmkfd.xn--p1ai"] == 2


@pytest.mark.parametrize("header", ["domain", "domains", "host", "hostname"])
def test_headers_comments_txt_and_psl(header):
    content = f"# comment\n{header},note\nexample.com,x\nco.uk,x\n127.0.0.1,x\nsub.example.com,x\nunknown.invalid,x\n".encode()
    parsed = parse_domain_file(content, 10)
    assert parsed.valid_domains == ["example.com", "sub.example.com"]
    assert parsed.invalid_lines == ["co.uk", "127.0.0.1", "unknown.invalid"]
    assert parsed.invalid_positions == [4, 5, 7]


@pytest.mark.parametrize(
    "content,error",
    [
        (b"\0PNG", "binary_file"),
        (b"\x01\x02", "binary_file"),
        (b'domain,note\nexample.com,"unfinished', "malformed_csv"),
    ],
)
def test_binary_and_malformed_rejected(content, error):
    assert parse_domain_file(content, 10).error == error


def test_record_limit_includes_duplicates_and_invalid():
    parsed = parse_domain_file(b"example.com\nexample.com\ninvalid\nexample.org", 3)
    assert parsed.truncated and parsed.total_records == 4


def test_large_quoted_note_remains_one_record():
    data = ('domain,note\nexample.com,"' + ("x" * (1024 * 1024)) + '\nexample.org"\n').encode()
    parsed = parse_domain_file(data, 2)
    assert (
        parsed.error is None
        and parsed.valid_domains == ["example.com"]
        and parsed.total_records == 1
    )


@pytest.mark.parametrize(
    "payload",
    [
        "=SUM(1,2)",
        "+1",
        "-1",
        "@lookup",
        " \t=1",
        "\t=1",
        "\r=1",
        "\n=1",
        "\x01=1",
        "\u200b=1",
        "\ufeff=1",
    ],
)
def test_formula_prefixes_in_all_text_cells_and_numeric_days(payload):
    now = datetime.now(UTC)
    domain = UserDomain(
        domain="example.com",
        note=payload,
        added_at=now,
        notify_expiry=True,
        notify_ns_change=False,
        notify_registrar_change=False,
        notify_status_change=False,
    )
    cache = WhoisCache(registrar=payload, status=[payload], expires_at=now - timedelta(days=2))
    row = _row_for(domain, cache, now=now)
    assert row[3] == row[4] == row[7] == "'" + payload
    assert row[2] == "-2"
    data, count = render_user_csv([(domain, cache)])
    records = list(csv.reader(io.StringIO(data.decode("utf-8-sig"), newline="")))
    assert count == 1 and len(records) == 2 and len(records[1]) == 8
    assert records[1][7] == "'" + payload
    assert parse_domain_file(data, 10).valid_domains == ["example.com"]


def test_real_csv_export_import_idn_quotes_and_multiline_notes():
    domain = UserDomain(
        domain="xn--e1afmkfd.xn--p1ai",
        note='Кириллица, "кавычки"\nexample.com',
        added_at=datetime.now(UTC),
        notify_expiry=True,
    )
    data, count = render_user_csv([(domain, None)])
    assert data.startswith(b"\xef\xbb\xbf") and count == 1
    rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"), newline="")))
    assert rows[1][0] == "пример.рф" and rows[1][7] == domain.note
    assert parse_domain_file(data, 10).valid_domains == [domain.domain]


def test_csv_comments_do_not_break_quotes_or_consume_multiline_notes():
    data = b'#comment,"unfinished\ndomain,note\nexample.com,"line\n# inside note\nother.com"\n# comment,"more\nexample.org,ok\n'
    parsed = parse_domain_file(data, 10)
    assert parsed.error is None and parsed.valid_domains == ["example.com", "example.org"]
    assert parsed.valid_positions == {"example.com": 3, "example.org": 7}


@pytest.mark.parametrize("domain", ["=1", "+1", "-1", "@sum", "\t=1", "\u200b=1"])
def test_untrusted_domain_cell_is_not_a_formula(domain):
    row = _row_for(
        UserDomain(domain=domain, added_at=datetime.now(UTC)), None, now=datetime.now(UTC)
    )
    assert row[0].startswith("'")


@pytest.mark.parametrize("content", [b"%PDF-1.0\nexample.com", b"PK\x03\x04data"])
def test_binary_format_magic_is_not_imported_as_partial_text(content):
    assert parse_domain_file(content, 10).error == "binary_file"


async def test_download_rejects_malformed_csv_after_valid_first_record(monkeypatch):
    from unittest.mock import AsyncMock, create_autospec

    from aiogram import Bot
    from aiogram.fsm.context import FSMContext
    from aiogram.types import Document, Message

    from src.bot.handlers import download
    from src.config.limits import Limits
    from src.db.models import User
    from src.locales import t

    message = create_autospec(Message, instance=True)
    message.document = Document(file_id="fixture", file_unique_id="fixture", file_size=10)
    message.answer = AsyncMock(spec=Message.answer.__get__(message, Message))
    state = create_autospec(FSMContext, instance=True)
    monkeypatch.setattr(
        download,
        "_download_document",
        create_autospec(
            download._download_document,
            return_value=b'domain,note\nexample.com,valid\nexample.org,"unterminated',
        ),
    )
    get_session = create_autospec(download.get_session)
    monkeypatch.setattr(download, "get_session", get_session)
    await download.on_document(
        message, state, User(id=17), "ru", create_autospec(Bot, instance=True), Limits()
    )
    message.answer.assert_awaited_once_with(t("download.parse_failed", "ru"))
    state.clear.assert_awaited_once()
    get_session.assert_not_called()


CSV_CELL_SEPARATORS = ["\u2028", "\u2029", "\u0085", "\v", "\f"]


@pytest.mark.parametrize("separator", CSV_CELL_SEPARATORS)
def test_unicode_cell_separators_renderer_standard_reader_parser_roundtrip(separator):
    domain = UserDomain(
        domain="original.example.com",
        note="memo" + separator + "unexpected.example.com",
        added_at=datetime.now(UTC),
        notify_expiry=True,
    )
    data, count = render_user_csv([(domain, None)])
    standard = list(csv.reader(io.StringIO(data.decode("utf-8-sig"), newline="")))
    assert count == 1 and len(standard) == 2 and len(standard[1]) == 8
    assert standard[1][7] == domain.note
    parsed = parse_domain_file(data, 10)
    assert parsed.error is None
    assert parsed.valid_domains == [domain.domain]
    assert parsed.total_records == 1 and parsed.total_lines == 2
    assert parsed.valid_positions == {domain.domain: 2}
    bounded = parse_domain_file(data, 1)
    assert bounded.total_records == 1 and not bounded.truncated


@pytest.mark.parametrize("separator", CSV_CELL_SEPARATORS)
@pytest.mark.parametrize("delimiter", [",", ";", "\t"])
def test_literal_external_csv_preserves_unicode_cell_text(separator, delimiter):
    # Deliberately literal, unquoted CSV from outside our renderer.
    raw = f"domain{delimiter}note\r\noriginal.example.com{delimiter}memo{separator}unexpected.example.com\r\n"
    standard = list(csv.reader(io.StringIO(raw, newline=""), delimiter=delimiter))
    assert len(standard) == 2 and standard[1][1] == "memo" + separator + "unexpected.example.com"
    parsed = parse_domain_file(raw.encode("utf-8"), 10)
    assert parsed.error is None and not parsed.truncated
    assert parsed.valid_domains == ["original.example.com"]
    assert parsed.total_records == 1 and parsed.total_lines == 2
    assert parsed.valid_positions == {"original.example.com": 2}


def test_txt_unicode_separator_policy_unchanged():
    parsed = parse_domain_file("example.com\u2028example.org".encode(), 10)
    assert parsed.valid_domains == ["example.com", "example.org"]
