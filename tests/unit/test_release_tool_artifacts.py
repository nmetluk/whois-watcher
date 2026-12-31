"""Real readers and ZIPs with synthetic HTTP, clocks, and Docker boundaries."""

import hashlib
import io
import json
import os
import signal
import stat
import subprocess
import urllib.error
import urllib.request
import warnings
import zipfile
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from email.message import Message
from pathlib import Path
from unittest.mock import create_autospec

import pytest

from scripts import ci_release as ci
from scripts import release_tool_artifacts as art

TOKEN = "fixture-secret"
LOCATION = "https://fixture.blob.core.windows.net/tool?signature=fixture-signed"
NOW = datetime(2026, 12, 31, 12, tzinfo=UTC)
HEAD = "a" * 40


class Reply(io.BytesIO):
    def __init__(self, data=b"", status=200, location=None):
        super().__init__(data)
        self.status = status
        self.headers = Message()
        if location is not None:
            self.headers["Location"] = location


def packed(name, body, *, mode=None, extra=None):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", compression=zipfile.ZIP_STORED) as archive:
        entry = zipfile.ZipInfo(name)
        entry.compress_type = zipfile.ZIP_STORED
        if mode is not None:
            entry.external_attr = mode << 16
        archive.writestr(entry, body)
        if extra is not None:
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", message="Duplicate name:", category=UserWarning)
                archive.writestr(extra, b"extra")
    return data.getvalue()


class Depot:
    def __init__(self, monkeypatch):
        self.bodies = {label: label.encode() * 2 for label, _ in art.TOOLS}
        specs = [
            (pin[0], len(body), hashlib.sha256(body).hexdigest(), pin[3])
            for pin, body in zip(
                (ci.BUILDX, ci.BUILDKIT, ci.COMPOSE), self.bodies.values(), strict=True
            )
        ]
        for kind, asset in zip(("BUILDX", "BUILDKIT", "COMPOSE"), specs, strict=True):
            monkeypatch.setattr(ci, kind, asset)
        self.tools = ci._tools()
        self.key = art.pinset(self.tools)
        self.run = {
            "id": 31,
            "workflow_id": 7,
            "path": art.WORKFLOW_PATH,
            "head_branch": "main",
            "event": "workflow_dispatch",
            "status": "completed",
            "conclusion": "success",
            "head_sha": HEAD,
            "repository": {"id": art.REPO_ID},
            "head_repository": {"id": art.REPO_ID},
            "run_attempt": 2,
        }
        self.job = {
            "name": art.PUBLISHER_JOB,
            "run_id": 31,
            "run_attempt": 2,
            "head_sha": HEAD,
            "head_branch": "main",
            "status": "completed",
            "conclusion": "success",
            "started_at": (NOW - timedelta(minutes=5)).isoformat(),
            "completed_at": (NOW - timedelta(minutes=2)).isoformat(),
        }
        self.zips = {
            tool.label: packed(tool.filename, self.bodies[tool.label]) for tool in self.tools
        }
        self.items = [
            {
                "id": i,
                "name": art.artifact_name(self.key, tool, 2),
                "expired": False,
                "created_at": (NOW - timedelta(minutes=3)).isoformat(),
                "expires_at": (NOW + timedelta(days=1)).isoformat(),
                "workflow_run": {
                    "id": 31,
                    "repository_id": art.REPO_ID,
                    "head_repository_id": art.REPO_ID,
                    "head_branch": "main",
                    "head_sha": HEAD,
                },
            }
            for i, tool in enumerate(self.tools, 1)
        ]
        self.choose = None
        self.redirect = LOCATION
        self.runs_count = 1
        self.item_count = None
        self.status = 200
        self.body_status = 200
        self.received = []
        self.remaining_time = []
        self.clock = None
        self.lookup_extra = 0
        self.interrupt = False
        self.update_archive()
        opener = create_autospec(urllib.request.OpenerDirector, instance=True)
        opener.open.side_effect = self.open
        self.delivery = art.ArtifactDelivery(
            self.tools, art.Transport(TOKEN, opener=opener), now=lambda: NOW
        )

    def update_archive(self):
        for item, tool in zip(self.items, self.tools, strict=True):
            data = self.zips[tool.label]
            item.update(
                size_in_bytes=len(data), digest="sha256:" + hashlib.sha256(data).hexdigest()
            )

    def open(self, request, timeout):
        self.remaining_time.append(timeout)
        self.received.append(request)
        url = request.full_url
        if url == LOCATION:
            assert request.get_header("Authorization") is None
            if self.interrupt:
                return create_interrupt()
            return Reply(self.zips[self.choose], status=self.body_status)
        assert (
            url.startswith(art.API + "/")
            and request.get_header("Authorization") == "Bearer " + TOKEN
        )
        if self.status != 200:
            return Reply(status=self.status)
        route = url.removeprefix(art.API)
        if route == f"/actions/workflows/{art.WORKFLOW_FILE}":
            if self.clock is not None:
                self.clock[0] += self.lookup_extra
            return Reply(json.dumps({"id": 7, "path": art.WORKFLOW_PATH}).encode())
        if route.startswith("/actions/workflows/7/runs?"):
            content = {
                "total_count": self.runs_count,
                "workflow_runs": [self.run] if self.runs_count else [],
            }
        elif route == "/actions/runs/31/artifacts?per_page=10":
            content = {
                "total_count": len(self.items) if self.item_count is None else self.item_count,
                "artifacts": self.items,
            }
        elif route == "/actions/runs/31/attempts/2/jobs?per_page=10":
            content = {"total_count": 1, "jobs": [self.job]}
        else:
            tool_id = int(route.split("/")[-2])
            self.choose = self.tools[tool_id - 1].label
            return Reply(status=302, location=self.redirect)
        return Reply(json.dumps(content).encode())


def create_interrupt():
    class Interrupt(Reply):
        def read(self, size):
            raise KeyboardInterrupt

    return Interrupt()


@pytest.fixture
def depot(monkeypatch):
    return Depot(monkeypatch)


def test_pins_are_canonical_and_each_field_matters():
    tools = ci._tools()
    assert art.pinset(tools) == "75c892132982dd0d23ad0900807d0ae84e670a1ed7ca9c891d2d8ff3a357db79"
    tool = tools[0]
    for i, value in enumerate(("https://example.invalid", 1, "b" * 64)):
        changed = replace(tool, asset=(*tool.asset[:i], value, *tool.asset[i + 1 :]))
        assert art.pinset((changed, *tools[1:])) != art.pinset(tools)
    assert art.pinset(tuple(reversed(tools))) != art.pinset(tools)


def test_preparation_to_delivery_preserves_bytes_and_checks_both_paths(
    tmp_path, depot, monkeypatch
):
    def upstream(url, timeout):
        label = next(tool.label for tool in depot.tools if tool.asset[0] == url)
        return Reply(depot.bodies[label])

    monkeypatch.setattr(
        ci.urllib.request,
        "urlopen",
        create_autospec(ci.urllib.request.urlopen, side_effect=upstream),
    )

    def download(path, asset):
        ci.download(path, asset, executable=False)

    stage = tmp_path / "producer"
    art.prepare(stage, depot.tools, download, seconds=180)
    for tool in depot.tools:
        immutable = stage / tool.filename
        assert immutable.stat().st_mode & 0o777 == 0o600
        depot.zips[tool.label] = packed(tool.filename, immutable.read_bytes())
    depot.update_archive()
    ci.urllib.request.urlopen.side_effect = AssertionError("direct route was opened")
    for tool in depot.tools:
        target = tmp_path / tool.filename
        ci.download(target, tool.asset, delivery=depot.delivery)
        assert target.read_bytes() == depot.bodies[tool.label]
        assert target.stat().st_mode & 0o777 == 0o700
    assert len(depot.received) == 4 + 2 * len(depot.tools)
    assert all(0 < t <= 10 for t in depot.remaining_time[:4])
    assert not list(tmp_path.glob("artifact-*"))


def test_preparation_independently_rejects_bad_hash(tmp_path, depot):
    def wrong(path, asset):
        path.write_bytes(b"x" * asset[1])

    stage = tmp_path / "producer"
    with pytest.raises(art.ArtifactError, match="artifact_prepare_digest"):
        art.prepare(stage, depot.tools, wrong, seconds=180)
    assert not stage.exists()


@pytest.mark.parametrize(
    "change,code",
    [
        ("foreign_repo", "artifact_run_source"),
        ("fork", "artifact_run_source"),
        ("workflow", "artifact_run_source"),
        ("path", "artifact_run_source"),
        ("branch", "artifact_run_source"),
        ("event", "artifact_run_source"),
        ("head", "artifact_metadata"),
        ("failure", "artifact_run_source"),
        ("foreign_item", "artifact_item_source"),
        ("old_sha", "artifact_item_source"),
        ("mixed", "artifact_incomplete"),
        ("spoof_attempt", "artifact_attempt"),
        ("created_outside", "artifact_attempt"),
        ("duplicate", "artifact_item_duplicate"),
        ("truncated", "artifact_metadata_truncated"),
        ("unauthorized", "artifact_access"),
    ],
)
def test_unproven_metadata_never_falls_back(tmp_path, depot, monkeypatch, change, code):
    if change in {"foreign_repo", "fork", "workflow", "path", "branch", "event", "head", "failure"}:
        updates = {
            "foreign_repo": ("repository", {"id": 9}),
            "fork": ("head_repository", {"id": 9}),
            "workflow": ("workflow_id", 9),
            "path": ("path", ".github/workflows/other.yml"),
            "branch": ("head_branch", "feature"),
            "event": ("event", "pull_request"),
            "head": ("head_sha", "not-a-sha"),
            "failure": ("conclusion", "failure"),
        }
        k, v = updates[change]
        depot.run[k] = v
    elif change == "foreign_item":
        depot.items[0]["workflow_run"]["head_repository_id"] = 9
    elif change == "old_sha":
        depot.items[0]["workflow_run"]["head_sha"] = "b" * 40
    elif change == "mixed":
        depot.items[0]["name"] = art.artifact_name(depot.key, depot.tools[0], 1)
    elif change == "spoof_attempt":
        depot.job["run_attempt"] = 1
    elif change == "created_outside":
        depot.items[0]["created_at"] = (NOW - timedelta(minutes=6)).isoformat()
    elif change == "duplicate":
        depot.items[1]["id"] = depot.items[0]["id"]
    elif change == "truncated":
        depot.item_count = 11
    else:
        depot.status = 403

    direct = create_autospec(ci.urllib.request.urlopen, side_effect=AssertionError("fallback"))
    monkeypatch.setattr(ci.urllib.request, "urlopen", direct)
    with pytest.raises(art.ArtifactError, match=f"^{code}$"):
        ci.download(tmp_path / "tool", ci.BUILDX, delivery=depot.delivery)
    direct.assert_not_called()
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("reason", ["missing", "expired", "different_pins"])
def test_clean_miss_uses_existing_window_and_is_not_repeated(tmp_path, depot, monkeypatch, reason):
    now = [0.0]
    depot.clock = now
    depot.lookup_extra = 9.0
    monkeypatch.setattr(ci.time, "monotonic", lambda: now[0])
    if reason == "missing":
        depot.runs_count = 0
    elif reason == "expired":
        for artifact in depot.items:
            artifact["expires_at"] = NOW.isoformat()
    else:
        for artifact in depot.items:
            artifact["name"] = artifact["name"].replace(depot.key, "9" * 64)

    def upstream(url, timeout):
        tool = next(tool for tool in depot.tools if tool.asset[0] == url)
        return Reply(depot.bodies[tool.label])

    monkeypatch.setattr(
        ci.urllib.request,
        "urlopen",
        create_autospec(ci.urllib.request.urlopen, side_effect=upstream),
    )
    timer = create_autospec(signal.setitimer)
    monkeypatch.setattr(signal, "setitimer", timer)
    ci.download(tmp_path / "buildx", ci.BUILDX, delivery=depot.delivery)
    ci.download(tmp_path / "compose", ci.COMPOSE, delivery=depot.delivery)
    assert [call.args[1] for call in timer.call_args_list] == [10, 171, 0, 180, 0]
    assert len(depot.received) == (2 if reason == "missing" else 4)
    assert ci.urllib.request.urlopen.call_count == 2


@pytest.mark.parametrize("duration,success", [(9.999, True), (10.001, False)])
def test_lookup_deadline_imposes_shared_limit(tmp_path, depot, monkeypatch, duration, success):
    now = [0.0]
    depot.clock = now
    depot.lookup_extra = duration
    monkeypatch.setattr(ci.time, "monotonic", lambda: now[0])
    if success:
        ci.download(tmp_path / "tool", ci.BUILDX, delivery=depot.delivery)
    else:
        with pytest.raises(art.ArtifactError, match="artifact_deadline"):
            ci.download(tmp_path / "tool", ci.BUILDX, delivery=depot.delivery)
        assert not list(tmp_path.iterdir())


def test_real_early_lookup_alarm_does_not_open_upstream(tmp_path, depot, monkeypatch):
    def blocking_open(request, timeout):
        ci.time.sleep(1)
        raise AssertionError("lookup was not interrupted")

    monkeypatch.setattr(art, "LOOKUP_SECONDS", 0.03)
    opener = create_autospec(urllib.request.OpenerDirector, instance=True)
    opener.open.side_effect = blocking_open
    delivery = art.ArtifactDelivery(
        depot.tools, art.Transport(TOKEN, opener=opener), now=lambda: NOW
    )
    previous = signal.getsignal(signal.SIGALRM)
    direct = create_autospec(ci.urllib.request.urlopen, side_effect=AssertionError("fallback"))
    monkeypatch.setattr(ci.urllib.request, "urlopen", direct)
    with pytest.raises(TimeoutError, match="artifact_lookup_deadline"):
        ci.download(tmp_path / "tool", ci.BUILDX, delivery=delivery)
    direct.assert_not_called()
    assert signal.getsignal(signal.SIGALRM) is previous
    assert signal.getitimer(signal.ITIMER_REAL)[0] == 0


@pytest.mark.parametrize(
    "location",
    [
        None,
        "http://fixture.blob.core.windows.net/tool",
        "https://fixture.blob.core.windows.net.evil.example/tool",
        "https://me:password@fixture.blob.core.windows.net/tool",
        "https://fixture.blob.core.windows.net:80/tool",
        "/tool",
        LOCATION + "#x",
    ],
)
def test_invalid_redirect_is_not_opened(tmp_path, depot, location):
    depot.redirect = location
    with pytest.raises(art.ArtifactError, match="^artifact_redirect$"):
        ci.download(tmp_path / "tool", ci.BUILDX, delivery=depot.delivery)
    assert len(depot.received) == 5
    assert not list(tmp_path.iterdir())


def test_redirect_policy_blocks_automatic_follow_with_authorization():
    request = urllib.request.Request(art.API, headers={"Authorization": "Bearer " + TOKEN})
    handler = art._NoRedirect()
    assert handler.redirect_request(request, None, 302, "Found", Message(), LOCATION) is None


@pytest.mark.parametrize(
    "change,code",
    [
        ("archive_hash", "artifact_archive_digest"),
        ("archive_append", "artifact_archive_size"),
        ("archive_truncate", "artifact_archive_size"),
        ("body_hash", "artifact_tool_digest"),
        ("body_size", "artifact_tool_size"),
        ("symlink", "artifact_member_type"),
        ("fifo", "artifact_member_type"),
        ("traversal", "artifact_member_type"),
        ("duplicate", "artifact_members"),
        ("extra", "artifact_members"),
        ("bad_zip", "artifact_zip"),
        ("second_redirect", "artifact_http_status"),
        ("size_limit", "artifact_archive_limit"),
    ],
)
def test_bad_delivery_never_chmods_or_falls_back(
    tmp_path, depot, monkeypatch, capsys, change, code
):
    tool = depot.tools[0]
    body = depot.bodies[tool.label]
    if change == "archive_hash":
        depot.items[0]["digest"] = "sha256:" + "7" * 64
    elif change == "archive_append":
        depot.zips[tool.label] += b"!"
    elif change == "archive_truncate":
        depot.zips[tool.label] = depot.zips[tool.label][:-1]
    elif change == "size_limit":
        depot.items[0]["size_in_bytes"] = tool.zip_limit + 1
    elif change == "second_redirect":
        depot.body_status = 302
    else:
        depot.zips[tool.label] = {
            "body_hash": packed(tool.filename, b"x" * len(body)),
            "body_size": packed(tool.filename, body + b"!"),
            "symlink": packed(tool.filename, body, mode=stat.S_IFLNK | 0o777),
            "fifo": packed(tool.filename, body, mode=stat.S_IFIFO | 0o777),
            "traversal": packed("../" + tool.filename, body),
            "duplicate": packed(tool.filename, body, extra=tool.filename),
            "extra": packed(tool.filename, body, extra="other"),
            "bad_zip": b"not a zip",
        }[change]
        depot.update_archive()
    upstream = create_autospec(ci.urllib.request.urlopen, side_effect=AssertionError("fallback"))
    monkeypatch.setattr(ci.urllib.request, "urlopen", upstream)
    chmod = create_autospec(os.fchmod, side_effect=AssertionError("chmod before verified"))
    monkeypatch.setattr(os, "fchmod", chmod)
    with pytest.raises(art.ArtifactError, match=f"^{code}$") as error:
        ci.download(tmp_path / "asset", tool.asset, delivery=depot.delivery)
    assert upstream.call_count == 0
    chmod.assert_not_called()
    assert not list(tmp_path.iterdir())
    diagnostic = capsys.readouterr().out + str(error.value)
    for secret in (TOKEN, LOCATION, str(tmp_path), "signature=", "Bearer"):
        assert secret not in diagnostic


def test_cancellation_cleanup_keeps_foreign_sibling_and_restores_alarm(tmp_path, depot):
    foreign = tmp_path / "keep"
    foreign.write_bytes(b"untouched")
    previous = signal.getsignal(signal.SIGALRM)
    depot.interrupt = True
    with pytest.raises(KeyboardInterrupt):
        ci.download(tmp_path / "asset", ci.BUILDX, delivery=depot.delivery)
    assert list(tmp_path.iterdir()) == [foreign]
    assert foreign.read_bytes() == b"untouched"
    assert signal.getsignal(signal.SIGALRM) is previous


def test_publish_is_exclusive_after_verifying(tmp_path, depot):
    existing = tmp_path / "tool"
    existing.write_bytes(b"leave intact")
    with pytest.raises(art.ArtifactError, match="artifact_io"):
        ci.download(existing, ci.BUILDX, delivery=depot.delivery)
    assert list(tmp_path.iterdir()) == [existing]
    assert existing.read_bytes() == b"leave intact"


@pytest.mark.parametrize("mode", ["installed", "missing", "permissions", "transport"])
def test_actual_plugin_selects_compose_and_omits_token(tmp_path, depot, monkeypatch, mode):
    monkeypatch.setattr(ci.sys, "platform", "linux")
    monkeypatch.setattr(ci.platform, "machine", lambda: "x86_64")
    monkeypatch.setenv("DOCKER_HOST", "unix:///synthetic")
    monkeypatch.delenv("DOCKER_CONTEXT", raising=False)
    monkeypatch.delenv("DOCKER_CONFIG", raising=False)
    monkeypatch.delenv("RUNNER_TEMP", raising=False)
    monkeypatch.setenv(art.TOKEN_ENV, TOKEN)
    installed = tmp_path / "compose-local"
    installed.write_bytes(b"installed")
    cli_error = subprocess.CalledProcessError(
        125,
        ["docker", "compose", "version"],
        stderr={
            "missing": "unknown flag: --short",
            "permissions": "permission denied",
            "transport": "Cannot connect to Docker daemon",
        }.get(mode, ""),
    )

    def command(args, env):
        assert art.TOKEN_ENV not in env and TOKEN not in env.values()
        if args[1] == "compose":
            if "DOCKER_CONFIG" in env:
                path = Path(env["DOCKER_CONFIG"]) / "cli-plugins/docker-compose"
                if mode == "installed":
                    assert path.samefile(installed)
                    return "2.99.0"
                assert path.read_bytes() == depot.bodies["compose"]
                return "5.8.1"
            if mode != "installed":
                raise cli_error
            return "2.99.0"
        if args[1] == "buildx":
            return "v0.39.1 fixture"
        if "json" in args[-1]:
            return json.dumps([{"Name": "compose", "Path": str(installed)}])
        return "daemon"

    @contextmanager
    def builder(root, env, cancellation, *, delivery=None):
        assert art.TOKEN_ENV not in env
        ci.download(root / "buildkit.tgz", ci.BUILDKIT, delivery=delivery)
        yield env

    monkeypatch.setattr(ci, "command", create_autospec(ci.command, side_effect=command))
    monkeypatch.setattr(ci, "builder", create_autospec(ci.builder, side_effect=builder))
    if mode in {"permissions", "transport"}:
        with (
            pytest.raises(subprocess.CalledProcessError) as error,
            ci.plugin(ci.Cancellation(), delivery=depot.delivery),
        ):
            pytest.fail("unexpectedly admitted the job")
        assert error.value is cli_error and not depot.received
        return
    with ci.plugin(ci.Cancellation(), delivery=depot.delivery) as env:
        assert art.TOKEN_ENV not in env
    requested = [
        request.full_url.rsplit("/", 2)[1]
        for request in depot.received
        if request.full_url.endswith("/zip")
    ]
    assert requested == (["1", "3", "2"] if mode == "missing" else ["1", "2"])


def test_off_entry_does_not_read_token_or_construct_artifact_transport(monkeypatch):
    class Environment(dict):
        def pop(self, key, *args):
            assert key != art.TOKEN_ENV
            return super().pop(key, *args)

    monkeypatch.setattr(os, "environ", Environment({art.TOKEN_ENV: TOKEN}))
    transport = create_autospec(art.Transport, side_effect=AssertionError("REST client used"))
    monkeypatch.setattr(art, "Transport", transport)
    run = create_autospec(ci.run, return_value=0)
    monkeypatch.setattr(ci, "run", run)
    assert ci.main() == 0
    assert not run.call_args.kwargs
    transport.assert_not_called()


def test_explicit_entry_consumes_token_before_child_boundary(monkeypatch):
    monkeypatch.setenv(art.SWITCH_ENV, "1")
    monkeypatch.setenv(art.TOKEN_ENV, TOKEN)

    def run(cancellation, *, delivery=None):
        assert art.TOKEN_ENV not in os.environ
        assert isinstance(delivery, art.ArtifactDelivery)
        return 0

    monkeypatch.setattr(ci, "run", create_autospec(ci.run, side_effect=run))
    assert ci.main() == 0


def test_storage_zip_with_streaming_data_descriptor(tmp_path, depot):
    class Stream(io.BytesIO):
        def seek(self, offset, whence=0):
            raise OSError("not seekable")

    outgoing = Stream()
    tool = depot.tools[0]
    with zipfile.ZipFile(outgoing, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr(tool.filename, depot.bodies[tool.label])
    depot.zips[tool.label] = outgoing.getvalue()
    depot.update_archive()
    ci.download(tmp_path / tool.filename, tool.asset, delivery=depot.delivery)
    assert (tmp_path / tool.filename).read_bytes() == depot.bodies[tool.label]


@pytest.mark.parametrize("extra", [0, 1])
def test_metadata_read_limit_is_inclusive(depot, extra):
    size = 64
    data = b"{}" + b" " * (size - 2 + extra)
    opener = create_autospec(urllib.request.OpenerDirector, instance=True)
    opener.open.return_value = Reply(data)
    client = art.Transport(TOKEN, opener=opener)
    if extra:
        with pytest.raises(art.ArtifactError, match="^artifact_metadata_limit$"):
            client.metadata("/fixture", size, lambda: 10.0)
    else:
        assert client.metadata("/fixture", size, lambda: 10.0) == ({}, size)


@pytest.mark.parametrize("duration,success", [(179.999, True), (180.001, False)])
def test_end_of_delivery_uses_original_absolute_deadline(
    tmp_path, depot, monkeypatch, duration, success
):
    now = [0.0]
    monkeypatch.setattr(ci.time, "monotonic", lambda: now[0])
    fetch = depot.delivery._transport._opener.open
    original = fetch.side_effect

    def serve(request, timeout):
        response = original(request, timeout)
        if request.full_url == LOCATION:

            class Late(Reply):
                def read(self, length):
                    now[0] = duration
                    return super().read(length)

            return Late(response.getvalue())
        return response

    fetch.side_effect = serve
    target = tmp_path / "asset"
    if success:
        ci.download(target, ci.BUILDX, delivery=depot.delivery)
        assert target.read_bytes() == depot.bodies["buildx"]
    else:
        with pytest.raises(TimeoutError, match="^tool_download_deadline$"):
            ci.download(target, ci.BUILDX, delivery=depot.delivery)
        assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    "key,untrusted",
    [
        ("GITHUB_REPOSITORY_ID", "1"),
        ("GITHUB_EVENT_NAME", "pull_request"),
        ("GITHUB_REF", "refs/heads/task/0159"),
        ("RUNNER_ENVIRONMENT", "self-hosted"),
    ],
)
def test_producer_rejects_untrusted_execution_context(key, untrusted):
    env = {
        "GITHUB_REPOSITORY": "nmetluk/whois-watcher",
        "GITHUB_REPOSITORY_ID": str(art.REPO_ID),
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_REF_PROTECTED": "true",
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_SHA": HEAD,
        "RUNNER_OS": "Linux",
        "RUNNER_ARCH": "X64",
        "RUNNER_ENVIRONMENT": "github-hosted",
    }
    art.producer_guard(env)
    env[key] = untrusted
    with pytest.raises(art.ArtifactError, match="artifact_producer_source"):
        art.producer_guard(env)


def test_inactive_templates_only_publish_three_exact_files():
    from yaml import BaseLoader, load

    root = Path(__file__).resolve().parents[2]
    template = root / "docs/ci-templates" / art.WORKFLOW_FILE
    data = load(template.read_text(), Loader=BaseLoader)
    assert set(data["on"]) == {"workflow_dispatch"}
    job = data["jobs"]["prepare"]
    assert job["environment"] == "release-tool-preparation"
    assert job["name"] == art.PUBLISHER_JOB and job["runs-on"] == "ubuntu-latest"
    uploads = [
        step for step in job["steps"] if step.get("uses", "").startswith("actions/upload-artifact@")
    ]
    assert len(uploads) == 3
    for step, tool in zip(uploads, ci._tools(), strict=True):
        assert step["with"]["path"] == "${{ steps.prepare.outputs.root }}/" + tool.filename
        assert step["with"]["name"] == (
            "release-tools-v1-${{ steps.prepare.outputs.pinset }}-"
            + tool.label
            + "-${{ github.run_attempt }}"
        )
        assert step["with"]["overwrite"] == "false"
        assert step["with"]["compression-level"] == "0"
    assert not (root / ".github/workflows" / art.WORKFLOW_FILE).exists()


def test_cancel_after_publish_syscall_removes_only_published_inode(tmp_path, depot, monkeypatch):
    prior = os.link

    def interrupt(source, target, *, follow_symlinks):
        prior(source, target, follow_symlinks=follow_symlinks)
        raise KeyboardInterrupt

    monkeypatch.setattr(os, "link", create_autospec(prior, side_effect=interrupt))
    existing = tmp_path / "existing"
    existing.write_bytes(b"keep")
    with pytest.raises(KeyboardInterrupt):
        ci.download(tmp_path / "tool", ci.BUILDX, delivery=depot.delivery)
    assert list(tmp_path.iterdir()) == [existing]
    assert existing.read_bytes() == b"keep"
