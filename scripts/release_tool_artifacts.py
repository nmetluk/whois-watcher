"""Opt-in CI transport for the exact upstream release-tool bytes."""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import stat
import struct
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO
from urllib.parse import urlsplit

REPO_ID = 1240092957
API = "https://api.github.com/repos/nmetluk/whois-watcher"
WORKFLOW_FILE = "release-tool-artifacts.yml"
WORKFLOW_PATH = f".github/workflows/{WORKFLOW_FILE}"
PUBLISHER_JOB = "Prepare release tools"
PLATFORM = "linux/amd64"
LOOKUP_SECONDS = 10
METADATA_LIMIT = 256 * 1024
ZIP_OVERHEAD = 64 * 1024
CHUNK = 1024 * 1024
TOKEN_ENV = "WW_RELEASE_ARTIFACT_TOKEN"
SWITCH_ENV = "WW_RELEASE_ARTIFACTS"

Asset = tuple[str, int, str, int]
Download = Callable[[Path, Asset], None]
TOOLS = (("buildx", "docker-buildx"), ("buildkit", "buildkit.tgz"), ("compose", "docker-compose"))


class ArtifactError(ValueError):
    """Fixed diagnostic codes only."""


@dataclass(frozen=True)
class Tool:
    label: str
    filename: str
    asset: Asset

    @property
    def zip_limit(self) -> int:
        return min(self.asset[3] * CHUNK, self.asset[1] + ZIP_OVERHEAD)


def toolset(buildx: Asset, buildkit: Asset, compose: Asset) -> tuple[Tool, ...]:
    return tuple(
        Tool(label, filename, asset)
        for (label, filename), asset in zip(TOOLS, (buildx, buildkit, compose), strict=True)
    )


def pinset(tools: tuple[Tool, ...]) -> str:
    pins = [
        {"label": t.label, "url": t.asset[0], "size": t.asset[1], "sha256": t.asset[2]}
        for t in tools
    ]
    content = json.dumps(
        {"platform": PLATFORM, "tools": pins},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("ascii")
    return hashlib.sha256(content).hexdigest()


def artifact_name(key: str, tool: Tool, attempt: int) -> str:
    return f"release-tools-v1-{key}-{tool.label}-{attempt}"


def positive(value: object) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise ArtifactError("artifact_metadata")
    return value


def record(value: object) -> dict:
    if not isinstance(value, dict):
        raise ArtifactError("artifact_metadata")
    return value


def sha(value: object, prefix: str = "", length: int = 64) -> str:
    if not isinstance(value, str) or not re.fullmatch(rf"{prefix}[0-9a-f]{{{length}}}", value):
        raise ArtifactError("artifact_metadata")
    return value[len(prefix) :]


def timestamp(value: object) -> datetime:
    if isinstance(value, str):
        try:
            result = datetime.fromisoformat(value)
            if result.utcoffset() is not None:
                return result
        except ValueError:
            pass
    raise ArtifactError("artifact_metadata")


def rows(data: dict, key: str, limit: int, *, window: bool = False) -> list[dict]:
    entries, count = data.get(key), data.get("total_count")
    if (
        not isinstance(count, int)
        or isinstance(count, bool)
        or count < 0
        or not isinstance(entries, list)
    ):
        raise ArtifactError("artifact_metadata")
    if len(entries) != min(count, limit) or (not window and count > limit):
        raise ArtifactError("artifact_metadata_truncated")
    return [record(entry) for entry in entries]


def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ArtifactError("artifact_metadata_duplicate")
    return result


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


def _storage_url(value: str | None) -> str:
    if value and not any(ord(char) <= 32 or ord(char) >= 127 for char in value):
        try:
            url = urlsplit(value)
            host = url.hostname or ""
            if (
                url.scheme == "https"
                and url.netloc == host
                and (
                    host == "results-receiver.actions.githubusercontent.com"
                    or re.fullmatch(r"[a-z0-9]+\.blob\.core\.windows\.net", host)
                )
                and url.path.startswith("/")
                and not url.fragment
            ):
                return value
        except ValueError:
            pass
    raise ArtifactError("artifact_redirect")


def _transport_error(exc: Exception) -> str:
    if isinstance(exc, TimeoutError) or (
        isinstance(exc, urllib.error.URLError) and isinstance(exc.reason, TimeoutError)
    ):
        return "artifact_network_timeout"
    return "artifact_network"


class Transport:
    """Fixed API origin; the storage request has no token and no redirect handler."""

    def __init__(self, token: str, *, opener: urllib.request.OpenerDirector | None = None):
        if not token or any(ord(char) <= 32 or ord(char) >= 127 for char in token):
            raise ArtifactError("artifact_token")
        self._token = token
        self._opener = opener or urllib.request.build_opener(_NoRedirect())

    @contextmanager
    def _open(self, url: str, remaining: Callable[[], float], *, api: bool) -> Iterator[BinaryIO]:
        request = urllib.request.Request(url)
        if api:
            request.add_header("Authorization", f"Bearer {self._token}")
            request.add_header("Accept", "application/vnd.github+json")
        try:
            response = self._opener.open(request, timeout=min(remaining(), 30))
        except urllib.error.HTTPError as error:
            response = error
        with response:
            yield response

    def metadata(
        self, endpoint: str, budget: int, remaining: Callable[[], float]
    ) -> tuple[dict, int]:
        category = "artifact_metadata"
        try:
            with self._open(API + endpoint, remaining, api=True) as response:
                _status(response, 200)
                data = bytearray()
                while True:
                    remaining()
                    chunk = response.read(min(CHUNK, budget + 1 - len(data)))
                    remaining()
                    if not chunk:
                        return record(json.loads(data, object_pairs_hook=unique)), len(data)
                    data.extend(chunk)
                    if len(data) > budget:
                        raise ArtifactError("artifact_metadata_limit")
        except (OSError, http.client.HTTPException) as error:
            category = _transport_error(error)
            if type(error) is TimeoutError and getattr(error, "release_alarm", None):
                raise error.with_traceback(None) from None
        except ArtifactError as error:
            category = str(error)
        except KeyboardInterrupt as error:
            error.__traceback__ = None
            raise error from None
        except (json.JSONDecodeError, UnicodeError, RecursionError):
            pass
        raise ArtifactError(category)

    def _transfer(
        self,
        identity: int,
        output: BinaryIO,
        size: int,
        digest: str,
        remaining: Callable[[], float],
        counted: Callable[[int], None],
    ) -> None:
        with self._open(f"{API}/actions/artifacts/{identity}/zip", remaining, api=True) as reply:
            _status(reply, 302)
            locations = reply.headers.get_all("Location", [])
            if len(locations) != 1:
                raise ArtifactError("artifact_redirect")
            location = _storage_url(locations[0])
        with self._open(location, remaining, api=False) as response:
            _status(response, 200)
            _copy(response, output, size, digest, remaining, "artifact_archive", counted)

    def transfer(
        self,
        identity: int,
        output: BinaryIO,
        size: int,
        digest: str,
        remaining: Callable[[], float],
        counted: Callable[[int], None],
    ) -> None:
        try:
            self._transfer(identity, output, size, digest, remaining, counted)
            return
        except ArtifactError as error:
            category = str(error)
        except (OSError, http.client.HTTPException) as error:
            category = _transport_error(error)
            if type(error) is TimeoutError and getattr(error, "release_alarm", None):
                # Strip request/response locals before allowing a controller deadline to escape.
                error.__traceback__ = None
                raise error from None
        except KeyboardInterrupt as error:
            error.__traceback__ = None
            raise error from None
        raise ArtifactError(category)


def _status(response: BinaryIO, expected: int) -> None:
    if response.status in (401, 403):
        raise ArtifactError("artifact_access")
    if response.status != expected:
        raise ArtifactError("artifact_http_status")


def _copy(
    source: BinaryIO,
    output: BinaryIO | None,
    size: int,
    sha256: str,
    remaining: Callable[[], float],
    code: str,
    counted: Callable[[int], None] | None = None,
) -> None:
    value = hashlib.sha256()
    size_read = 0
    while True:
        remaining()
        chunk = source.read(min(CHUNK, size + 1 - size_read))
        size_read += len(chunk)
        if counted is not None:
            counted(size_read)
        remaining()
        if size_read > size:
            raise ArtifactError(code + "_size")
        if not chunk:
            break
        if output is not None:
            try:
                output.write(chunk)
            except OSError as error:
                if type(error) is TimeoutError and getattr(error, "release_alarm", None):
                    raise
                raise ArtifactError("artifact_io") from None
        value.update(chunk)
    if size_read != size:
        raise ArtifactError(code + "_size")
    if value.hexdigest() != sha256:
        raise ArtifactError(code + "_digest")


@dataclass(frozen=True)
class Run:
    id: int
    attempt: int
    head: str

    @classmethod
    def read(cls, data: dict, workflow_id: int) -> Run:
        if (
            data.get("workflow_id") != workflow_id
            or data.get("path") != WORKFLOW_PATH
            or record(data.get("repository")).get("id") != REPO_ID
            or record(data.get("head_repository")).get("id") != REPO_ID
            or data.get("head_branch") != "main"
            or data.get("event") != "workflow_dispatch"
            or data.get("status") != "completed"
            or data.get("conclusion") != "success"
        ):
            raise ArtifactError("artifact_run_source")
        return cls(
            positive(data.get("id")),
            positive(data.get("run_attempt")),
            sha(data.get("head_sha"), length=40),
        )

    def window(self, data: dict) -> tuple[datetime, datetime]:
        jobs = rows(data, "jobs", 10)
        publisher = [job for job in jobs if job.get("name") == PUBLISHER_JOB]
        if len(publisher) != 1:
            raise ArtifactError("artifact_attempt")
        job = publisher[0]
        if (
            job.get("run_id") != self.id
            or job.get("run_attempt") != self.attempt
            or job.get("head_sha") != self.head
            or job.get("head_branch") != "main"
            or job.get("status") != "completed"
            or job.get("conclusion") != "success"
        ):
            raise ArtifactError("artifact_attempt")
        start = timestamp(job.get("started_at"))
        end = timestamp(job.get("completed_at"))
        if start >= end:
            raise ArtifactError("artifact_attempt")
        return start, end


@dataclass(frozen=True)
class Artifact:
    id: int
    size: int
    sha256: str
    created: datetime
    expires: datetime
    expired: bool

    @classmethod
    def read(cls, item: dict, tool: Tool, *, current_pins: bool) -> Artifact:
        size = positive(item.get("size_in_bytes"))
        if size > (tool.zip_limit if current_pins else tool.asset[3] * CHUNK):
            raise ArtifactError("artifact_archive_limit")
        created = timestamp(item.get("created_at"))
        expires = timestamp(item.get("expires_at"))
        expired = item.get("expired")
        if not isinstance(expired, bool) or created >= expires:
            raise ArtifactError("artifact_metadata")
        return cls(
            positive(item.get("id")),
            size,
            sha(item.get("digest"), "sha256:"),
            created,
            expires,
            expired,
        )


def _check_owner(item: dict, run: Run) -> None:
    owner = record(item.get("workflow_run"))
    if (
        owner.get("id") != run.id
        or owner.get("repository_id") != REPO_ID
        or owner.get("head_repository_id") != REPO_ID
        or owner.get("head_branch") != "main"
        or owner.get("head_sha") != run.head
    ):
        raise ArtifactError("artifact_item_source")


def resolve(
    tools: tuple[Tool, ...],
    transport: Transport,
    remaining: Callable[[], float],
    now: Callable[[], datetime],
) -> tuple[int, dict[Asset, Artifact]] | None:
    key = pinset(tools)
    budget = METADATA_LIMIT

    def get(endpoint: str) -> dict:
        nonlocal budget
        result, consumed = transport.metadata(endpoint, budget, remaining)
        budget -= consumed
        remaining()
        return result

    endpoint = f"/actions/workflows/{WORKFLOW_FILE}"
    workflow = get(endpoint)
    if workflow.get("path") != WORKFLOW_PATH:
        raise ArtifactError("artifact_workflow")
    workflow_id = positive(workflow.get("id"))
    candidates = rows(
        get(
            f"/actions/workflows/{workflow_id}/runs"
            "?branch=main&event=workflow_dispatch&status=success&per_page=5"
        ),
        "workflow_runs",
        5,
        window=True,
    )
    runs = [Run.read(item, workflow_id) for item in candidates]
    if len({run.id for run in runs}) != len(runs):
        raise ArtifactError("artifact_run_duplicate")

    for run in runs:
        entries = rows(get(f"/actions/runs/{run.id}/artifacts?per_page=10"), "artifacts", 10)
        by_label = {tool.label: tool for tool in tools}
        matched: dict[Asset, Artifact] = {}
        ids = set()
        names = set()
        attempt_keys = set()
        for item in entries:
            name = item.get("name")
            identity = positive(item.get("id"))
            if not isinstance(name, str) or identity in ids or name in names:
                raise ArtifactError("artifact_item_duplicate")
            ids.add(identity)
            names.add(name)
            _check_owner(item, run)
            match = re.fullmatch(
                r"release-tools-v1-([0-9a-f]{64})-(buildx|buildkit|compose)-([1-9][0-9]{0,8})", name
            )
            if match is None:
                raise ArtifactError("artifact_attempt")
            other_key, label, attempt_text = match.groups()
            attempt = int(attempt_text)
            if attempt > run.attempt:
                raise ArtifactError("artifact_attempt")
            tool = by_label[label]
            item_metadata = Artifact.read(item, tool, current_pins=other_key == key)
            if attempt == run.attempt:
                if tool.asset in matched:
                    raise ArtifactError("artifact_item_duplicate")
                attempt_keys.add(other_key)
                matched[tool.asset] = item_metadata
        if not entries:
            continue
        if len(matched) != len(tools) or len(attempt_keys) != 1:
            raise ArtifactError("artifact_incomplete")
        start, end = run.window(
            get(f"/actions/runs/{run.id}/attempts/{run.attempt}/jobs?per_page=10")
        )
        if any(not start <= artifact.created <= end for artifact in matched.values()):
            raise ArtifactError("artifact_attempt")
        if key not in attempt_keys:
            continue
        current = now()
        if any(artifact.expired or artifact.expires <= current for artifact in matched.values()):
            continue
        return run.id, matched
    return None


def _index(file: BinaryIO) -> int:
    # The pinned producer emits one ZIP32 member and no archive comment.
    length = file.seek(0, os.SEEK_END)
    if length < 22:
        raise ArtifactError("artifact_zip")
    file.seek(-22, os.SEEK_END)
    magic, disk, first_disk, disk_count, count, size, offset, comment = struct.unpack(
        "<4s4H2IH", file.read(22)
    )
    if magic != b"PK\x05\x06" or disk or first_disk or comment:
        raise ArtifactError("artifact_zip")
    if disk_count != 1 or count != 1:
        raise ArtifactError("artifact_members")
    if not 0 < size <= ZIP_OVERHEAD or size + offset != length - 22:
        raise ArtifactError("artifact_zip")
    return offset


def _member_extent(file: BinaryIO, entry: zipfile.ZipInfo, index: int) -> None:
    if entry.header_offset != 0:
        raise ArtifactError("artifact_members")
    file.seek(0)
    header = file.read(30)
    if len(header) != 30 or header[:4] != b"PK\x03\x04":
        raise ArtifactError("artifact_zip")
    _, _, flags, method, _, _, crc, packed, original, name_len, extra_len = struct.unpack(
        "<4s5H3I2H", header
    )
    end = 30 + name_len + extra_len + entry.compress_size
    if flags != entry.flag_bits or method != entry.compress_type or end > index:
        raise ArtifactError("artifact_zip")
    recorded = (entry.CRC, entry.compress_size, entry.file_size)
    if flags & 8:
        trailer = index - end
        if trailer not in (12, 16):
            raise ArtifactError("artifact_members")
        file.seek(end)
        if trailer == 16 and file.read(4) != b"PK\x07\x08":
            raise ArtifactError("artifact_zip")
        descriptor = file.read(12)
        if len(descriptor) != 12 or struct.unpack("<3I", descriptor) != recorded:
            raise ArtifactError("artifact_zip")
    elif end != index or (crc, packed, original) != recorded:
        raise ArtifactError("artifact_members")


def _unpack(archive: Path, target: Path, tool: Tool, remaining: Callable[[], float]) -> None:
    with archive.open("rb") as file:
        index = _index(file)
        with zipfile.ZipFile(file) as source:
            entries = source.infolist()
            if len(entries) != 1:
                raise ArtifactError("artifact_members")
            entry = entries[0]
            if (
                entry.orig_filename != tool.filename
                or stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG)
                or entry.external_attr & 0x18
                or entry.flag_bits & 1
                or entry.compress_type != zipfile.ZIP_STORED
            ):
                raise ArtifactError("artifact_member_type")
            if entry.file_size != tool.asset[1] or entry.compress_size != entry.file_size:
                raise ArtifactError("artifact_tool_size")
            _member_extent(file, entry, index)
            with source.open(entry) as member, _private_file(target) as output:
                _copy(member, output, tool.asset[1], tool.asset[2], remaining, "artifact_tool")
                output.flush()
                remaining()
                os.fchmod(output.fileno(), 0o700)


def _private_file(path: Path) -> BinaryIO:
    return os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb")


def _emit(event: str, **fields: int | float | str) -> None:
    try:
        print(
            f"Release tool artifact {event}: " + json.dumps(fields, separators=(",", ":")),
            flush=True,
        )
    except OSError as error:
        if type(error) is TimeoutError and getattr(error, "release_alarm", None):
            raise


@contextmanager
def _publish(source: Path, target: Path) -> Iterator[None]:
    own = source.stat()
    success = False
    try:
        os.link(source, target, follow_symlinks=False)
        yield
        success = True
    finally:
        if not success:
            with suppress(FileNotFoundError):
                if os.path.samestat(target.lstat(), own):
                    target.unlink()


class ArtifactDelivery:
    """One resolution for the job. A clean miss keeps the existing upstream transport."""

    def __init__(
        self,
        tools: tuple[Tool, ...],
        transport: Transport,
        *,
        now: Callable[[], datetime] | None = None,
    ):
        self._tools = {tool.asset: tool for tool in tools}
        self._transport = transport
        self._now = now or (lambda: datetime.now(UTC))
        self._resolved = False
        self._selection: tuple[int, dict[Asset, Artifact]] | None = None

    @property
    def unresolved(self) -> bool:
        return not self._resolved

    def select(self, started: float, remaining: Callable[[], float]) -> None:
        if self._resolved:
            raise ArtifactError("artifact_resolution_repeated")
        try:
            self._selection = resolve(
                tuple(self._tools.values()),
                self._transport,
                lambda: min(remaining(), _until(started + LOOKUP_SECONDS)),
                self._now,
            )
        except (ArtifactError, TimeoutError, KeyboardInterrupt) as failure:
            category = (
                str(failure)
                if isinstance(failure, ArtifactError)
                else (
                    "artifact_cancelled"
                    if isinstance(failure, KeyboardInterrupt)
                    else "artifact_deadline"
                )
            )
            _emit(
                "failure",
                tool="buildx",
                stage="selection",
                category=category,
                bytes_returned=0,
                elapsed_seconds=round(time.monotonic() - started, 3),
            )
            raise
        self._resolved = True

    def get(self, path: Path, asset: Asset, started: float, remaining: Callable[[], float]) -> bool:
        if asset not in self._tools or self.unresolved:
            raise ArtifactError("artifact_asset")
        tool = self._tools[asset]
        if self._selection is None:
            _emit(
                "miss",
                tool=tool.label,
                stage="selection",
                bytes_returned=0,
                elapsed_seconds=round(time.monotonic() - started, 3),
            )
            return False

        run_id, entries = self._selection
        item = entries[asset]
        count = 0
        stage = "archive"

        def counted(value: int) -> None:
            nonlocal count
            count = value

        category = "artifact_zip"
        try:
            staging = tempfile.TemporaryDirectory(prefix="artifact-", dir=path.parent)
            with staging as temp:
                zip_path, extracted = Path(temp) / "download.zip", Path(temp) / tool.filename
                with _private_file(zip_path) as archive:
                    self._transport.transfer(
                        item.id, archive, item.size, item.sha256, remaining, counted
                    )
                stage = "verification"
                _unpack(zip_path, extracted, tool, remaining)
                zip_path.unlink()
                remaining()
                with _publish(extracted, path):
                    staging.cleanup()
                    remaining()
        except ArtifactError as failure:
            category = str(failure)
        except OSError as failure:
            if type(failure) is TimeoutError and getattr(failure, "release_alarm", None):
                raise failure.with_traceback(None) from None
            category = "artifact_io"
        except (zipfile.BadZipFile, NotImplementedError, EOFError, struct.error):
            pass
        except KeyboardInterrupt:
            _emit(
                "failure",
                tool=tool.label,
                stage=stage,
                category="artifact_cancelled",
                run_id=run_id,
                artifact_id=item.id,
                bytes_returned=count,
                elapsed_seconds=round(time.monotonic() - started, 3),
            )
            raise
        else:
            _emit(
                "verified",
                tool=tool.label,
                stage=stage,
                run_id=run_id,
                artifact_id=item.id,
                bytes_returned=count,
                elapsed_seconds=round(time.monotonic() - started, 3),
            )
            return True

        _emit(
            "failure",
            tool=tool.label,
            stage=stage,
            category=category,
            run_id=run_id,
            artifact_id=item.id,
            bytes_returned=count,
            elapsed_seconds=round(time.monotonic() - started, 3),
        )
        raise ArtifactError(category)


def _until(deadline: float) -> float:
    left = deadline - time.monotonic()
    if left <= 0:
        raise ArtifactError("artifact_deadline")
    return left


def prepare(root: Path, tools: tuple[Tool, ...], download: Download, *, seconds: float) -> None:
    """Stage only original bytes, with a second size and digest check, no execution."""
    root.mkdir(mode=0o700)
    try:
        for tool in tools:
            path = root / tool.filename
            started = time.monotonic()
            download(path, tool.asset)
            with path.open("rb") as source:
                _copy(
                    source,
                    None,
                    tool.asset[1],
                    tool.asset[2],
                    lambda started=started: _until(started + seconds),
                    "artifact_prepare",
                )
                os.fchmod(source.fileno(), 0o600)
    except BaseException:
        for tool in tools:
            (root / tool.filename).unlink(missing_ok=True)
        root.rmdir()
        raise


def producer_guard(env: Mapping[str, str]) -> None:
    if (
        env.get("GITHUB_REPOSITORY") != "nmetluk/whois-watcher"
        or env.get("GITHUB_REPOSITORY_ID") != str(REPO_ID)
        or env.get("GITHUB_REF") != "refs/heads/main"
        or env.get("GITHUB_REF_PROTECTED") != "true"
        or env.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
        or env.get("RUNNER_OS") != "Linux"
        or env.get("RUNNER_ARCH") != "X64"
        or env.get("RUNNER_ENVIRONMENT") != "github-hosted"
    ):
        raise ArtifactError("artifact_producer_source")
    sha(env.get("GITHUB_SHA"), length=40)
