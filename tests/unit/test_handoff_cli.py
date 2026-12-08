"""Workflow regressions: real local Git, offline structured GitHub responses."""

from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import shutil
import subprocess
import sys
from contextlib import AbstractContextManager
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "handoff.py"
BRANCH = "task/0001-example"
URL = "https://github.com/example/project/pull/42"
SESSION = "docs/sessions/report.md"


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


@pytest.fixture
def cli(tmp_path: Path) -> ModuleType:
    root = tmp_path / "checkout"
    root.mkdir()
    spec = importlib.util.spec_from_file_location("handoff_under_test", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for key, value in {
        "ROOT": root,
        "HANDOFF": root / "handoff",
        "TASKS_DIR": root / "handoff/tasks",
        "INDEX_FILE": root / "handoff/INDEX.md",
        "SESSIONS_DIR": root / "docs/sessions",
    }.items():
        setattr(module, key, value)
    module.TASKS_DIR.mkdir(parents=True)
    module.SESSIONS_DIR.mkdir(parents=True)
    (root / SESSION).write_text("# Report\n", encoding="utf-8")
    module.write_task(
        module.TASKS_DIR / "TASK-0001-example.md",
        {
            "id": "TASK-0001",
            "title": "Example",
            "status": "open",
            "depends_on": [],
            "area": "infra",
        },
        "# Task\n",
    )
    module.cmd_board(argparse.Namespace())
    git(root, "init", "-b", "main")
    git(root, "config", "user.name", "Workflow Test")
    git(root, "config", "user.email", "test@example.invalid")
    git(root, "config", "commit.gpgsign", "false")
    git(root, "add", ".")
    git(root, "commit", "-m", "initial")
    origin = tmp_path / "origin.git"
    git(tmp_path, "init", "--bare", str(origin))
    git(root, "remote", "add", "origin", str(origin))
    git(root, "push", "-u", "origin", "main")
    return module


def files(cli: ModuleType) -> dict[Path, bytes]:
    return {p: p.read_bytes() for p in [*cli.iter_task_files(), cli.INDEX_FILE]}


def metadata(cli: ModuleType) -> dict[str, object]:
    return cli.read_frontmatter(cli.find_task("TASK-0001"))[0]


def update(cli: ModuleType, **values: object) -> None:
    path = cli.find_task("TASK-0001")
    meta, body = cli.read_frontmatter(path)
    meta.update(values)
    cli.write_task(path, meta, body)
    cli.cmd_board(argparse.Namespace())


def commit(cli: ModuleType) -> None:
    git(cli.ROOT, "add", ".")
    git(cli.ROOT, "commit", "--allow-empty", "-m", "update")


def claim(cli: ModuleType) -> int:
    return cli.main(["claim", "TASK-0001", "--owner", "codex"])


def prepare_submit(cli: ModuleType) -> str:
    assert claim(cli) == 0
    commit(cli)
    git(cli.ROOT, "push", "-u", "origin", BRANCH)
    return git(cli.ROOT, "rev-parse", "HEAD")


def pr_data(sha: str) -> dict[str, object]:
    return {
        "html_url": URL,
        "state": "open",
        "draft": False,
        "merged_at": None,
        "merge_commit_sha": None,
        "head": {"ref": BRANCH, "sha": sha, "repo": {"full_name": "example/project"}},
        "base": {"ref": "main", "repo": {"full_name": "example/project"}},
    }


def checks_data(cli: ModuleType, sha: str) -> list[dict[str, object]]:
    return [
        {
            "check_runs": [
                {"name": name, "head_sha": sha, "status": "completed", "conclusion": "success"}
                for name in sorted(cli.REQUIRED_CHECKS)
            ]
        }
    ]


def github(
    cli: ModuleType,
    sha: str,
    *,
    pr: dict[str, object] | None = None,
    checks: list[dict[str, object]] | None = None,
    statuses: list[dict[str, object]] | None = None,
    failure: bool = False,
) -> AbstractContextManager[object]:
    """Keep real Git except origin URL; mock the external gh executable boundary."""
    original = cli._run
    response = pr if pr is not None else pr_data(sha)
    runs = checks if checks is not None else checks_data(cli, sha)
    states = statuses if statuses is not None else [{"sha": sha, "statuses": []}]

    def run(command: list[str]) -> str:
        if command == ["git", "remote", "get-url", "origin"]:
            return "https://github.com/example/project.git"
        if command[0] == "gh":
            if failure:
                raise cli.WorkflowError("gh: auth/network failure")
            endpoint = command[2]
            if "/pulls/" in endpoint:
                return json.dumps(response)
            if "/check-runs" in endpoint:
                assert sha in endpoint
                return json.dumps(runs)
            if "/status?" in endpoint:
                assert sha in endpoint
                return json.dumps(states)
            pytest.fail(f"Unexpected API endpoint: {endpoint}")
        return original(command)

    return patch.object(cli, "_run", autospec=True, side_effect=run)


def submit(cli: ModuleType, *extra: str) -> int:
    return cli.main(["submit", "TASK-0001", "--pr", URL, "--session", SESSION, *extra])


def test_claim_real_git(cli: ModuleType) -> None:
    assert claim(cli) == 0
    assert git(cli.ROOT, "branch", "--show-current") == BRANCH
    assert metadata(cli)["status"] == "claimed"
    assert metadata(cli)["owner"] == "codex"
    assert cli.INDEX_FILE.read_text() == cli.render_index()


@pytest.mark.parametrize(
    "problem",
    [
        "local_branch",
        "remote_branch",
        "dirty",
        "stale",
        "dependency",
        "owner",
        "claimed",
        "wrong_branch",
        "no_origin",
    ],
)
def test_claim_refused_without_mutation(cli: ModuleType, problem: str) -> None:
    if problem == "local_branch":
        git(cli.ROOT, "branch", BRANCH)
    elif problem == "remote_branch":
        git(cli.ROOT, "push", "origin", f"HEAD:refs/heads/{BRANCH}")
    elif problem == "dirty":
        (cli.ROOT / "untracked").write_text("user changes")
    elif problem == "stale":
        commit(cli)
    elif problem == "dependency":
        dep = cli.TASKS_DIR / "TASK-0002-dependency.md"
        cli.write_task(dep, {"id": "TASK-0002", "status": "open"}, "# Dep\n")
        update(cli, depends_on=["TASK-0002"])
        commit(cli)
        git(cli.ROOT, "push", "origin", "main")
    elif problem in {"owner", "claimed"}:
        update(cli, **({"owner": "other"} if problem == "owner" else {"status": "claimed"}))
        commit(cli)
    elif problem == "wrong_branch":
        git(cli.ROOT, "checkout", "-b", "other")
    elif problem == "no_origin":
        git(cli.ROOT, "remote", "remove", "origin")
    before = files(cli)
    assert claim(cli) != 0
    assert files(cli) == before


def test_claim_git_checkout_failure(cli: ModuleType) -> None:
    original = cli._git

    def command(args: list[str]) -> str:
        if args[0] == "checkout":
            raise cli.WorkflowError("git failure")
        return original(args)

    before = files(cli)
    with patch.object(cli, "_git", autospec=True, side_effect=command):
        assert claim(cli) != 0
    assert files(cli) == before
    assert git(cli.ROOT, "branch", "--show-current") == "main"


@pytest.mark.parametrize("target", ["task", "index", "render"])
def test_claim_write_failure_rolls_back(cli: ModuleType, target: str) -> None:
    before = files(cli)
    original = cli._replace_bytes

    def replace(path: Path, data: bytes) -> None:
        if path == (cli.find_task("TASK-0001") if target == "task" else cli.INDEX_FILE):
            raise OSError("disk error")
        original(path, data)

    if target == "render":
        mock = patch.object(
            cli, "render_index", autospec=True, side_effect=OSError("render failure")
        )
    else:
        mock = patch.object(cli, "_replace_bytes", autospec=True, side_effect=replace)
    with mock:
        assert claim(cli) != 0
    assert files(cli) == before
    # The newly created branch is left for inspection; no destructive rollback.
    assert git(cli.ROOT, "branch", "--show-current") == BRANCH


def test_no_git_is_not_bypass(cli: ModuleType) -> None:
    before = files(cli)
    assert cli.main(["claim", "TASK-0001", "--no-git"]) != 0
    assert files(cli) == before


@pytest.mark.parametrize("alias", [False, True])
def test_submit_and_status_alias(cli: ModuleType, alias: bool) -> None:
    sha = prepare_submit(cli)
    with github(cli, sha):
        if alias:
            result = cli.main(
                ["status", "TASK-0001", "in_review", "--pr", URL, "--session", SESSION]
            )
        else:
            result = submit(cli)
    assert result == 0
    meta = metadata(cli)
    assert meta["status"] == "in_review"
    assert meta["validated_head_sha"] == sha
    assert meta["session"] == SESSION
    assert meta["pr"] == URL
    assert cli.main(["validate"]) == 0


@pytest.mark.parametrize(
    "problem",
    [
        "repo",
        "base",
        "head",
        "sha",
        "draft",
        "closed",
        "unmerged",
        "no_checks",
        "missing_check",
        "red",
        "pending",
        "cancelled",
        "skipped_required",
        "old_check",
        "optional_red",
        "status_pending",
        "network",
        "unpublished",
        "dirty",
        "wrong_branch",
        "bad_json",
        "changed_head",
    ],
)
def test_submit_failures_preserve_bytes(
    cli: ModuleType, problem: str, capsys: pytest.CaptureFixture[str]
) -> None:
    sha = prepare_submit(cli)
    pr = pr_data(sha)
    checks = checks_data(cli, sha)
    statuses = [{"sha": sha, "statuses": []}]
    if problem == "repo":
        pr["head"]["repo"]["full_name"] = "other/project"
    elif problem == "base":
        pr["base"]["ref"] = "develop"
    elif problem == "head":
        pr["head"]["ref"] = "other"
    elif problem == "sha":
        pr["head"]["sha"] = "a" * 40
    elif problem == "draft":
        pr["draft"] = True
    elif problem in {"closed", "unmerged"}:
        pr["state"] = "closed"
    elif problem == "no_checks":
        checks = [{"check_runs": []}]
    elif problem == "missing_check":
        checks[0]["check_runs"].pop()
    elif problem in {"red", "cancelled", "skipped_required"}:
        checks[0]["check_runs"][0]["conclusion"] = {
            "red": "failure",
            "cancelled": "cancelled",
            "skipped_required": "skipped",
        }[problem]
    elif problem == "pending":
        checks[0]["check_runs"][0]["status"] = "in_progress"
    elif problem == "old_check":
        checks[0]["check_runs"][0]["head_sha"] = "a" * 40
    elif problem == "optional_red":
        checks[0]["check_runs"].append(
            {"name": "Optional", "head_sha": sha, "status": "completed", "conclusion": "failure"}
        )
    elif problem == "status_pending":
        statuses[0]["statuses"] = [{"context": "external", "state": "pending"}]
    elif problem == "unpublished":
        commit(cli)
        # Keep PR/check mocks current so only origin publication rejects this HEAD.
        sha = git(cli.ROOT, "rev-parse", "HEAD")
        pr = pr_data(sha)
        checks = checks_data(cli, sha)
        statuses = [{"sha": sha, "statuses": []}]
    elif problem == "dirty":
        (cli.ROOT / "user-file").write_text("dirty")
    elif problem == "wrong_branch":
        git(cli.ROOT, "checkout", "main")
    before = files(cli)
    with github(cli, sha, pr=pr, checks=checks, statuses=statuses, failure=problem == "network"):
        if problem == "bad_json":
            with patch.object(cli, "_gh_json", autospec=True, return_value=[]):
                assert submit(cli) != 0
        elif problem == "changed_head":
            changed = copy.deepcopy(pr)
            changed["head"]["sha"] = "a" * 40
            with patch.object(
                cli,
                "read_pr",
                autospec=True,
                side_effect=[("example/project", pr), ("example/project", changed)],
            ):
                assert submit(cli) != 0
        else:
            assert submit(cli) != 0
    if problem == "unpublished":
        assert "HEAD не опубликован в origin" in capsys.readouterr().err
    assert files(cli) == before


@pytest.mark.parametrize("conclusion", ["neutral", "skipped"])
def test_optional_checks_can_be_neutral_or_skipped(cli: ModuleType, conclusion: str) -> None:
    sha = prepare_submit(cli)
    checks = checks_data(cli, sha)
    checks[0]["check_runs"].append(
        {"name": "Optional", "head_sha": sha, "status": "completed", "conclusion": conclusion}
    )
    with github(cli, sha, checks=checks):
        assert submit(cli) == 0


@pytest.mark.parametrize(
    "session",
    [
        "../escape.md",
        "/tmp/outside.md",
        "docs/sessions/../../README.md",
        "docs/sessions/missing.md",
        "docs/sessions/report.txt",
        "docs/sessions/link.md",
    ],
)
def test_unsafe_sessions(
    cli: ModuleType, tmp_path: Path, session: str, capsys: pytest.CaptureFixture[str]
) -> None:
    prepare_submit(cli)
    outside = tmp_path / "outside.md"
    outside.write_text("# Outside")
    if session.endswith("link.md"):
        (cli.SESSIONS_DIR / "link.md").symlink_to(outside)
        commit(cli)
        git(cli.ROOT, "push", "origin", BRANCH)
    sha = git(cli.ROOT, "rev-parse", "HEAD")
    assert git(cli.ROOT, "ls-remote", "--heads", "origin", BRANCH).split()[0] == sha
    before = files(cli)
    with github(cli, sha):
        assert submit(cli, "--session", session) != 0
    assert "error: session:" in capsys.readouterr().err
    assert files(cli) == before


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/other/project/pull/42",
        "https://evil.invalid/example/project/pull/42",
        "https://github.com/example/project/pull/42?x=1",
    ],
)
def test_foreign_pr_url(cli: ModuleType, url: str) -> None:
    sha = prepare_submit(cli)
    before = files(cli)
    with github(cli, sha):
        assert submit(cli, "--pr", url) != 0
    assert files(cli) == before


@pytest.mark.parametrize("alias", [False, True])
def test_done_merged_and_idempotent(cli: ModuleType, alias: bool) -> None:
    sha = prepare_submit(cli)
    with github(cli, sha):
        assert submit(cli) == 0
    pr = pr_data(sha)
    pr.update(state="closed", merged_at="2026-12-09T12:00:00Z", merge_commit_sha="b" * 40)
    command = ["status", "TASK-0001", "done"] if alias else ["done", "TASK-0001"]
    with github(cli, sha, pr=pr):
        assert cli.main(command) == 0
        before = files(cli)
        assert cli.main(command) == 0
        assert files(cli) == before
    assert metadata(cli)["merge_commit"] == "b" * 40
    assert cli.main(["validate"]) == 0


@pytest.mark.parametrize(
    "problem", ["open", "closed_unmerged", "network", "base", "repo", "head", "missing_commit"]
)
def test_done_refused_without_merge(cli: ModuleType, problem: str) -> None:
    sha = prepare_submit(cli)
    with github(cli, sha):
        assert submit(cli) == 0
    pr = pr_data(sha)
    pr.update(state="closed", merged_at="2026-12-09T12:00:00Z", merge_commit_sha="b" * 40)
    if problem == "open":
        pr["state"] = "open"
    elif problem == "closed_unmerged":
        pr["merged_at"] = None
    elif problem == "missing_commit":
        pr["merge_commit_sha"] = None
    elif problem == "base":
        pr["base"]["ref"] = "develop"
    elif problem in {"repo", "head"}:
        pr["head"]["ref" if problem == "head" else "repo"] = (
            "other" if problem == "head" else {"full_name": "other/project"}
        )
    before = files(cli)
    with github(cli, sha, pr=pr, failure=problem == "network"):
        assert cli.main(["done", "TASK-0001"]) != 0
        assert cli.main(["status", "TASK-0001", "done"]) != 0
    assert files(cli) == before


def test_blocked_transitions(cli: ModuleType) -> None:
    assert claim(cli) == 0
    before = files(cli)
    assert cli.main(["status", "TASK-0001", "blocked", "--reason", " "]) != 0
    assert files(cli) == before
    assert cli.main(["status", "TASK-0001", "blocked", "--reason", "waiting"]) == 0
    assert metadata(cli)["blocked_reason"] == "waiting"
    assert cli.main(["status", "TASK-0001", "claimed"]) == 0
    assert "blocked_reason" not in metadata(cli)
    assert cli.main(["status", "TASK-0001", "open"]) != 0


@pytest.mark.parametrize(
    "problem", ["cycle", "self", "duplicate", "branch", "session", "sha", "index"]
)
def test_offline_validate(cli: ModuleType, problem: str) -> None:
    if problem == "cycle":
        cli.write_task(
            cli.TASKS_DIR / "TASK-0002-other.md",
            {"id": "TASK-0002", "status": "open", "depends_on": ["TASK-0001"]},
            "# Task",
        )
        update(cli, depends_on=["TASK-0002"])
    elif problem == "self":
        update(cli, depends_on=["TASK-0001"])
    elif problem == "duplicate":
        shutil.copy(cli.find_task("TASK-0001"), cli.TASKS_DIR / "TASK-0001-duplicate.md")
        cli.cmd_board(argparse.Namespace())
    elif problem == "branch":
        update(cli, branch="task/9999-other")
    elif problem == "session":
        update(cli, status="in_review", session="docs/sessions/missing.md")
    elif problem == "sha":
        update(cli, validated_head_sha="short")
    elif problem == "index":
        cli.INDEX_FILE.write_text("stale")
    assert cli.main(["validate"]) != 0
    if problem == "duplicate":
        before = files(cli)
        assert claim(cli) != 0
        assert files(cli) == before


def test_legacy_done_without_pr_sha(cli: ModuleType) -> None:
    update(cli, status="done", session=SESSION)
    assert cli.main(["validate"]) == 0
    before = files(cli)
    assert cli.main(["done", "TASK-0001"]) != 0
    assert files(cli) == before


def test_real_cli_argparse_and_claim(cli: ModuleType) -> None:
    destination = cli.ROOT / "scripts/handoff.py"
    destination.parent.mkdir()
    shutil.copy(SCRIPT, destination)
    commit(cli)
    git(cli.ROOT, "push", "origin", "main")
    result = subprocess.run(
        [sys.executable, str(destination), "claim", "TASK-0001", "--owner", "subprocess"],
        capture_output=True,
        text=True,
        cwd=cli.ROOT,
    )
    assert result.returncode == 0, result.stderr
    assert metadata(cli)["owner"] == "subprocess"
    assert git(cli.ROOT, "branch", "--show-current") == BRANCH
    before = files(cli)
    repeated = subprocess.run(
        [sys.executable, str(destination), "claim", "TASK-0001"],
        capture_output=True,
        text=True,
        cwd=cli.ROOT,
    )
    assert repeated.returncode != 0
    assert files(cli) == before


def test_legacy_exceptions_are_exact_and_offline_only(cli: ModuleType) -> None:
    report = cli.ROOT / "docs/decisions.md"
    report.write_text("# Historical ADR")
    with patch.dict(
        cli.LEGACY_FIELDS, {"TASK-0001": {"session": "docs/decisions.md", "branch": "main"}}
    ):
        update(cli, status="done", session="docs/decisions.md", branch="main")
        assert cli.main(["validate"]) == 0
        before = files(cli)
        assert cli.main(["done", "TASK-0001"]) != 0
        assert files(cli) == before
        update(cli, session="docs/other.md")
        assert cli.main(["validate"]) != 0
        update(cli, session="docs/decisions.md", validated_head_sha="a" * 40)
        assert cli.main(["validate"]) != 0


@pytest.mark.parametrize(
    "error",
    [
        FileNotFoundError("gh missing"),
        subprocess.TimeoutExpired("gh", 60),
        subprocess.CalledProcessError(1, "gh", stderr="secret"),
    ],
)
def test_external_command_failure_is_nonzero(
    cli: ModuleType, error: Exception, capsys: pytest.CaptureFixture[str]
) -> None:
    before = files(cli)
    with patch.object(cli.subprocess, "run", autospec=True, side_effect=error):
        assert claim(cli) != 0
    assert files(cli) == before
    assert "secret" not in capsys.readouterr().err


def test_invalid_github_json(cli: ModuleType) -> None:
    sha = prepare_submit(cli)
    update(cli, status="in_review", branch=BRANCH, session=SESSION, pr=URL)
    before = files(cli)
    with patch.object(
        cli,
        "_run",
        autospec=True,
        side_effect=["https://github.com/example/project.git", "{invalid"],
    ):
        assert cli.main(["done", "TASK-0001"]) != 0
    assert files(cli) == before
    assert sha


def test_submit_rejects_ignored_untracked_report(
    cli: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    prepare_submit(cli)
    (cli.ROOT / ".gitignore").write_text("docs/sessions/ignored.md\n")
    commit(cli)
    git(cli.ROOT, "push", "origin", BRANCH)
    (cli.SESSIONS_DIR / "ignored.md").write_text("# Not published")
    sha = git(cli.ROOT, "rev-parse", "HEAD")
    assert git(cli.ROOT, "ls-remote", "--heads", "origin", BRANCH).split()[0] == sha
    before = files(cli)
    with github(cli, sha):
        assert submit(cli, "--session", "docs/sessions/ignored.md") != 0
    assert "git ls-files:" in capsys.readouterr().err
    assert files(cli) == before


def test_submit_from_blocked_clears_reason(cli: ModuleType) -> None:
    sha = prepare_submit(cli)
    assert cli.main(["status", "TASK-0001", "blocked", "--reason", "waiting for CI"]) == 0
    commit(cli)
    git(cli.ROOT, "push", "origin", BRANCH)
    sha = git(cli.ROOT, "rev-parse", "HEAD")
    with github(cli, sha):
        assert submit(cli) == 0
    assert "blocked_reason" not in metadata(cli)


def test_paginated_checks_and_statuses(cli: ModuleType) -> None:
    sha = prepare_submit(cli)
    runs = checks_data(cli, sha)[0]["check_runs"]
    checks = [{"check_runs": runs[:1]}, {"check_runs": runs[1:]}]
    statuses = [
        {"sha": sha, "statuses": []},
        {"sha": sha, "statuses": [{"context": "external", "state": "success"}]},
    ]
    with github(cli, sha, checks=checks, statuses=statuses):
        assert submit(cli) == 0


def test_malformed_filename_fails_validate(cli: ModuleType) -> None:
    path = cli.find_task("TASK-0001")
    path.rename(path.with_name("TASK-0001.md"))
    cli.cmd_board(argparse.Namespace())
    assert cli.main(["validate"]) != 0


@pytest.mark.parametrize("component", ["file", "directory"])
@pytest.mark.parametrize("target_published", [False, True])
def test_submit_rejects_symlink_report_components(
    cli: ModuleType,
    component: str,
    target_published: bool,
    capsys: pytest.CaptureFixture[str],
) -> None:
    prepare_submit(cli)
    if component == "file":
        target = cli.SESSIONS_DIR / "local-only.md"
        target.write_text("# Actual report\n")
        link = cli.SESSIONS_DIR / "linked-report.md"
        link.symlink_to(target.name)
        session = "docs/sessions/linked-report.md"
    else:
        directory = cli.SESSIONS_DIR / "local-only"
        directory.mkdir()
        target = directory / "report.md"
        target.write_text("# Actual report\n")
        link = cli.SESSIONS_DIR / "linked"
        link.symlink_to(directory.name, target_is_directory=True)
        session = "docs/sessions/linked/report.md"
    if not target_published:
        (cli.ROOT / ".gitignore").write_text(target.relative_to(cli.ROOT).as_posix() + "\n")
    commit(cli)
    git(cli.ROOT, "push", "origin", BRANCH)
    sha = git(cli.ROOT, "rev-parse", "HEAD")
    assert git(cli.ROOT, "ls-remote", "--heads", "origin", BRANCH).split()[0] == sha
    # The committed link does not publish an ignored target's Markdown bytes.
    assert git(cli.ROOT, "ls-tree", "HEAD", "--", link.relative_to(cli.ROOT).as_posix()).startswith(
        "120000 blob "
    )
    assert (
        bool(git(cli.ROOT, "ls-tree", "HEAD", "--", target.relative_to(cli.ROOT).as_posix()))
        is target_published
    )
    assert git(cli.ROOT, "status", "--porcelain", "--untracked-files=all") == ""
    before = files(cli)
    with github(cli, sha):
        assert submit(cli, "--session", session) != 0
    assert "session: symlink" in capsys.readouterr().err
    assert files(cli) == before
