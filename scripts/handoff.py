#!/usr/bin/env python3
"""Кроссплатформенный CLI управления handoff-задачами.

Источник правды по процессу — ``handoff/README.md``. Этот скрипт
автоматизирует рутину, чтобы исполнитель и архитектор не вводили
команды руками: создание задач, доску ``handoff/INDEX.md``, смену
статуса, валидацию для CI, скелет аудита.

Зависимостей нет — только стандартная библиотека (работает на
Windows/macOS/Linux, Python 3.11+). Не импортирует код проекта.

Примеры:
    python scripts/handoff.py new --title "Багфикс wishlist" --milestone v0.8.1 --adr 034
    python scripts/handoff.py list --status open
    python scripts/handoff.py board
    python scripts/handoff.py claim TASK-0001 --owner claude-code
    python scripts/handoff.py submit TASK-0001 --pr https://github.com/owner/repo/pull/1 --session docs/sessions/report.md
    python scripts/handoff.py done TASK-0001
    python scripts/handoff.py validate
    python scripts/handoff.py audit --section "v0.9.0 поддомены"
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse

# --- расположение в репозитории -------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
HANDOFF = ROOT / "handoff"
TASKS_DIR = HANDOFF / "tasks"
AUDITS_DIR = HANDOFF / "audits"
TEMPLATES_DIR = HANDOFF / "templates"
INDEX_FILE = HANDOFF / "INDEX.md"
SESSIONS_DIR = ROOT / "docs" / "sessions"

ALLOWED_STATUS = ("open", "claimed", "in_review", "blocked", "done")
ALLOWED_AREA = ("code", "docs", "infra", "audit")
TASK_RE = re.compile(r"^TASK-(\d{4})$")

# Frozen historical exceptions (before TASK-0133), never used by transitions.
LEGACY_FIELDS = {
    "TASK-0012": {"session": "docs/decisions.md"},
    "TASK-0021": {"session": "docs/decisions.md"},
    "TASK-0026": {"session": "docs/decisions.md"},
    "TASK-0030": {"session": "handoff/audits/AUDIT-2026-05-31-v0-12-subdomain-monitor.md"},
    "TASK-0042": {"branch": "task/0041-deep-email-button"},
    "TASK-0043": {"session": "handoff/audits/AUDIT-2026-06-02-v0-13-deep-email.md"},
    "TASK-0054": {"session": "handoff/audits/AUDIT-2026-06-08-v0-14-stabilization.md"},
    "TASK-0062": {"session": "handoff/audits/AUDIT-2026-06-09-v0-15-admin-ops.md"},
    "TASK-0064": {"session": "docs/decisions.md"},
    "TASK-0071": {"session": "handoff/audits/AUDIT-2026-06-10-v0-16-webapp-security.md"},
    "TASK-0085": {"branch": "main (прямой hotfix архитектора, по решению владельца)"},
    "TASK-0086": {"branch": "main (прямой фикс архитектора, по решению владельца)"},
    "TASK-0088": {"branch": "— (диагностика на прод-машине; в git идёт только отчёт)"},
    "TASK-0089": {"branch": "main (прямой hotfix архитектора, по решению владельца)"},
    "TASK-0090": {"branch": "main (прямой фикс архитектора, по решению владельца)"},
    "TASK-0092": {"branch": "main (прямой фикс архитектора, по решению владельца)"},
    "TASK-0093": {"branch": "— (диагностика на VDS; в git идёт только отчёт)"},
    "TASK-0094": {"branch": "main (прямой фикс архитектора, по решению владельца)"},
    "TASK-0096": {
        "branch": "— (инфра: whois-proxy 34ec1b8/5d19325 + хосты; в whois-watcher только отчёт)"
    },
}

# Поля frontmatter задачи в стабильном порядке.
TASK_FIELDS = (
    "id",
    "title",
    "status",
    "milestone",
    "adr",
    "area",
    "depends_on",
    "branch",
    "owner",
    "session",
    "pr",
    "created",
    "blocked_reason",
)

_CYR = {
    "а": "a",
    "б": "b",
    "в": "v",
    "г": "g",
    "д": "d",
    "е": "e",
    "ё": "e",
    "ж": "zh",
    "з": "z",
    "и": "i",
    "й": "y",
    "к": "k",
    "л": "l",
    "м": "m",
    "н": "n",
    "о": "o",
    "п": "p",
    "р": "r",
    "с": "s",
    "т": "t",
    "у": "u",
    "ф": "f",
    "х": "h",
    "ц": "c",
    "ч": "ch",
    "ш": "sh",
    "щ": "sch",
    "ъ": "",
    "ы": "y",
    "ь": "",
    "э": "e",
    "ю": "yu",
    "я": "ya",
}


# --- мини-парсер frontmatter ----------------------------------------------
def _parse_value(raw: str) -> object:
    raw = raw.strip()
    if raw.startswith("[") and raw.endswith("]"):
        inner = raw[1:-1].strip()
        if not inner:
            return []
        return [p.strip().strip("'\"") for p in inner.split(",") if p.strip()]
    if (raw.startswith('"') and raw.endswith('"')) or (raw.startswith("'") and raw.endswith("'")):
        return raw[1:-1]
    return raw


def _dump_value(value: object) -> str:
    if isinstance(value, list):
        return "[" + ", ".join(str(v) for v in value) + "]"
    text = str(value)
    if text == "":
        return '""'
    return text


def read_frontmatter(path: Path) -> tuple[dict[str, object], str]:
    """Возвращает (frontmatter, body). Без frontmatter → ({}, весь текст)."""
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}, text
    lines = text.splitlines()
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return {}, text
    meta: dict[str, object] = {}
    for line in lines[1:end]:
        if not line.strip() or ":" not in line:
            continue
        key, _, raw = line.partition(":")
        meta[key.strip()] = _parse_value(raw)
    body = "\n".join(lines[end + 1 :]).lstrip("\n")
    return meta, body


def write_task(path: Path, meta: dict[str, object], body: str) -> None:
    out = ["---"]
    for key in TASK_FIELDS:
        if key in meta:
            out.append(f"{key}: {_dump_value(meta[key])}")
    # неизвестные ключи — сохраняем в конце, чтобы ничего не терять
    for key, val in meta.items():
        if key not in TASK_FIELDS:
            out.append(f"{key}: {_dump_value(val)}")
    out.append("---")
    out.append("")
    out.append(body.rstrip("\n"))
    out.append("")
    _replace_bytes(path, "\n".join(out).encode("utf-8"))


# --- утилиты ---------------------------------------------------------------
def slugify(title: str) -> str:
    text = "".join(_CYR.get(ch, ch) for ch in title.lower())
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text or "task"


def iter_task_files() -> list[Path]:
    if not TASKS_DIR.exists():
        return []
    return sorted(p for p in TASKS_DIR.glob("TASK-*.md"))


def load_tasks() -> list[dict[str, object]]:
    tasks = []
    for path in iter_task_files():
        meta, _ = read_frontmatter(path)
        meta["_path"] = str(path.relative_to(ROOT))
        tasks.append(meta)
    return tasks


_ID_IN_NAME = re.compile(r"^TASK-(\d{4})")


def next_id() -> str:
    nums = [int(m.group(1)) for p in iter_task_files() if (m := _ID_IN_NAME.match(p.stem))]
    return f"TASK-{(max(nums) + 1) if nums else 1:04d}"


def find_task(task_id: str) -> Path:
    if not TASK_RE.fullmatch(task_id):
        raise WorkflowError("невалидный task id")
    matches = list(TASKS_DIR.glob(f"{task_id}-*.md"))
    if not matches:
        raise WorkflowError(f"задача {task_id} не найдена в {TASKS_DIR}")
    if len(matches) != 1 or read_frontmatter(matches[0])[0].get("id") != task_id:
        raise WorkflowError(f"неоднозначная задача {task_id}")
    if sum(t.get("id") == task_id for t in load_tasks()) != 1:
        raise WorkflowError(f"дублирующийся id {task_id}")
    return matches[0]


class WorkflowError(Exception):
    """A refused workflow operation; no success or metadata update."""


def _run(command: list[str]) -> str:
    try:
        result = subprocess.run(
            command, cwd=ROOT, check=True, capture_output=True, text=True, timeout=60
        )
    except (OSError, subprocess.SubprocessError) as exc:
        # Do not echo stderr: remote URLs/credential helpers can contain secrets.
        raise WorkflowError(
            f"{command[0]} {command[1]}: ошибка команды; проверь git/gh, auth и сеть"
        ) from exc
    return result.stdout.strip()


def _git(args: list[str]) -> str:
    return _run(["git", *args])


def _clean() -> None:
    if _git(["status", "--porcelain", "--untracked-files=all"]):
        raise WorkflowError("рабочая копия не чиста; сначала commit или сохрани изменения отдельно")


def task_branch(path: Path, meta: dict[str, object]) -> str:
    return f"task/{str(meta['id']).split('-')[1]}-{path.stem.split('-', 2)[2]}"


def safe_session(value: object) -> str:
    text = str(value or "")
    path = Path(text)
    if path.is_absolute() or ".." in path.parts or path.suffix != ".md":
        raise WorkflowError("session: нужен относительный Markdown-путь внутри docs/sessions/")
    candidate = ROOT
    for part in path.parts:
        candidate = candidate / part
        if candidate.is_symlink():
            raise WorkflowError("session: symlink в пути отчёта запрещён")
    resolved = (ROOT / path).resolve()
    if (
        not text.startswith("docs/sessions/")
        or not resolved.is_relative_to(SESSIONS_DIR.resolve())
        or not resolved.is_relative_to(ROOT.resolve() / "docs" / "sessions")
        or not resolved.is_file()
    ):
        raise WorkflowError("session: файл отсутствует или выходит за docs/sessions/")
    return path.as_posix()


def _replace_bytes(path: Path, content: bytes) -> None:
    """Replace one file atomically, on the same filesystem (also on Windows)."""
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def save_transition(path: Path, meta: dict[str, object], body: str) -> None:
    """Restore original bytes on write/render failure; never alter other tasks."""
    originals = {p: p.read_bytes() if p.exists() else None for p in (path, INDEX_FILE)}
    try:
        write_task(path, meta, body)
        _replace_bytes(INDEX_FILE, render_index().encode("utf-8"))
    except Exception:
        for target, content in originals.items():
            if content is None:
                target.unlink(missing_ok=True)
            elif not target.exists() or target.read_bytes() != content:
                _replace_bytes(target, content)
        raise


def repository() -> str:
    remote = _git(["remote", "get-url", "origin"])
    match = re.fullmatch(
        r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)([\w.-]+/[\w.-]+?)(?:\.git)?",
        remote,
    )
    if not match:
        raise WorkflowError("origin должен указывать на GitHub repository (HTTPS или SSH)")
    return match[1]


def _gh_json(args: list[str]) -> object:
    try:
        return json.loads(_run(["gh", "api", *args]))
    except (ValueError, TypeError) as exc:
        raise WorkflowError("gh: некорректный JSON") from exc


def read_pr(value: object, branch: str) -> tuple[str, dict[str, object]]:
    repo = repository()
    url = str(value or "")
    parsed = urlparse(url)
    match = re.fullmatch(r"/([\w.-]+/[\w.-]+)/pull/([1-9][0-9]*)", parsed.path)
    if (
        parsed.scheme != "https"
        or parsed.netloc != "github.com"
        or parsed.query
        or parsed.fragment
        or not match
        or match[1] != repo
    ):
        raise WorkflowError("PR URL должен относиться к repository origin на github.com")
    data = _gh_json([f"repos/{repo}/pulls/{match[2]}"])
    if not isinstance(data, dict):
        raise WorkflowError("gh: отсутствуют данные PR")
    try:
        correct = (
            data["html_url"] == url
            and data["base"]["repo"]["full_name"] == repo
            and data["base"]["ref"] == "main"
            and data["head"]["repo"]["full_name"] == repo
            and data["head"]["ref"] == branch
            and re.fullmatch(r"[0-9a-f]{40}", data["head"]["sha"])
        )
    except (KeyError, TypeError):
        correct = False
    if not correct:
        raise WorkflowError("PR: repository/base/head не соответствуют задаче")
    return repo, data


REQUIRED_CHECKS = {"WebApp build", "Lint, type-check, tests", "Validate handoff tasks"}


def check_ci(repo: str, sha: str) -> None:
    pages = _gh_json(
        [f"repos/{repo}/commits/{sha}/check-runs?per_page=100", "--paginate", "--slurp"]
    )
    statuses = _gh_json(
        [f"repos/{repo}/commits/{sha}/status?per_page=100", "--paginate", "--slurp"]
    )
    try:
        # GitHub's default filter=latest excludes obsolete reruns of each check.
        checks = [check for page in pages for check in page["check_runs"]]
        found = {check["name"] for check in checks}
        if not found >= REQUIRED_CHECKS:
            raise WorkflowError("CI: отсутствуют обязательные проверки")
        for check in checks:
            allowed = (
                {"success"}
                if check["name"] in REQUIRED_CHECKS
                else {"success", "neutral", "skipped"}
            )
            if (
                check["head_sha"] != sha
                or check["status"] != "completed"
                or check["conclusion"] not in allowed
            ):
                raise WorkflowError(f"CI: проверка {check['name']} не зелёная на текущем SHA")
        if not isinstance(statuses, list) or not statuses:
            raise WorkflowError("CI: некорректные commit statuses")
        for page in statuses:
            if page["sha"] != sha or any(item["state"] != "success" for item in page["statuses"]):
                raise WorkflowError("CI: commit status не зелёный на текущем SHA")
    except (KeyError, TypeError) as exc:
        raise WorkflowError("CI: некорректный ответ GitHub") from exc


# --- render INDEX ----------------------------------------------------------
def render_index() -> str:
    tasks = load_tasks()
    order = {s: i for i, s in enumerate(ALLOWED_STATUS)}
    tasks.sort(key=lambda t: (order.get(str(t.get("status")), 99), str(t.get("id"))))
    lines = [
        "# INDEX — доска задач",
        "",
        "> АВТО-генерируется `python scripts/handoff.py board`. Не править руками.",
        "",
        f"Всего задач: {len(tasks)}",
        "",
        "| ID | Статус | Майлстоун | ADR | Область | Тема | Ветка |",
        "|----|--------|-----------|-----|---------|------|-------|",
    ]
    for t in tasks:
        lines.append(
            "| {id} | {status} | {ms} | {adr} | {area} | {title} | {branch} |".format(
                id=t.get("id", "?"),
                status=t.get("status", "?"),
                ms=t.get("milestone", "") or "—",
                adr=t.get("adr", "") or "—",
                area=t.get("area", "") or "—",
                title=t.get("title", ""),
                branch=t.get("branch", "") or "—",
            )
        )
    lines.append("")
    return "\n".join(lines)


# --- команды ---------------------------------------------------------------
def cmd_new(args: argparse.Namespace) -> int:
    TASKS_DIR.mkdir(parents=True, exist_ok=True)
    tid = next_id()
    slug = args.slug or slugify(args.title)
    path = TASKS_DIR / f"{tid}-{slug}.md"
    tmpl_path = TEMPLATES_DIR / "task.md"
    _, body = read_frontmatter(tmpl_path) if tmpl_path.exists() else ({}, "")
    body = body.replace("TASK-NNNN", tid).replace("NNNN", tid.split("-")[1])
    meta: dict[str, object] = {
        "id": tid,
        "title": args.title,
        "status": "open",
        "milestone": args.milestone or "",
        "adr": args.adr or "",
        "area": args.area,
        "depends_on": args.depends.split(",") if args.depends else [],
        "branch": "",
        "owner": "",
        "session": "",
        "pr": "",
        "created": dt.date.today().isoformat(),
    }
    write_task(path, meta, body or f"# {tid} — {args.title}\n")
    INDEX_FILE.write_text(render_index(), encoding="utf-8")
    print(f"создан {path.relative_to(ROOT)}")
    print("заполни тело по шаблону, затем: git add handoff/ && git commit && git push")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    tasks = load_tasks()
    if args.status:
        tasks = [t for t in tasks if str(t.get("status")) == args.status]
    if args.milestone:
        tasks = [t for t in tasks if str(t.get("milestone")) == args.milestone]
    if not tasks:
        print("(нет задач под фильтром)")
        return 0
    for t in tasks:
        print(
            f"{t.get('id'):10} [{t.get('status')!s:9}] "
            f"{t.get('milestone') or '—':8} {t.get('title')}"
        )
    return 0


def cmd_board(_: argparse.Namespace) -> int:
    HANDOFF.mkdir(parents=True, exist_ok=True)
    INDEX_FILE.write_text(render_index(), encoding="utf-8")
    print(f"обновлён {INDEX_FILE.relative_to(ROOT)}")
    return 0


def cmd_claim(args: argparse.Namespace) -> int:
    path = find_task(args.task)
    meta, body = read_frontmatter(path)
    if args.no_git:
        raise WorkflowError("--no-git запрещён: claim требует проверенного git checkout")
    if meta.get("status") != "open" or meta.get("owner") or meta.get("branch"):
        raise WorkflowError(
            "claim требует open без владельца и ветки; существующий claim не перезаписывается"
        )
    for dep in meta.get("depends_on", []) or []:
        if read_frontmatter(find_task(str(dep)))[0].get("status") != "done":
            raise WorkflowError(f"зависимость {dep} ещё не done")
    if _git(["branch", "--show-current"]) != "main":
        raise WorkflowError("claim требует ветку main")
    _clean()
    _git(["fetch", "origin", "+refs/heads/main:refs/remotes/origin/main"])
    if _git(["rev-parse", "HEAD"]) != _git(["rev-parse", "refs/remotes/origin/main"]):
        raise WorkflowError(
            "main устарел/расходится с origin/main; обнови git pull --ff-only origin main"
        )
    branch = task_branch(path, meta)
    if _git(["for-each-ref", "--format=%(refname)", f"refs/heads/{branch}"]):
        raise WorkflowError(f"ветка {branch} уже существует локально")
    if _git(["ls-remote", "--heads", "origin", f"refs/heads/{branch}"]):
        raise WorkflowError(f"ветка {branch} уже существует в origin")
    _git(["checkout", "-b", branch])
    if _git(["branch", "--show-current"]) != branch:
        raise WorkflowError("git не переключил рабочую ветку")
    meta.update(status="claimed", owner=args.owner or "", branch=branch)
    save_transition(path, meta, body)
    print(f"{args.task} → claimed локально, ветка {branch}; опубликуй commit + push")
    return 0


def cmd_submit(args: argparse.Namespace) -> int:
    path = find_task(args.task)
    meta, body = read_frontmatter(path)
    if meta.get("status") not in {"claimed", "blocked", "in_review"}:
        raise WorkflowError("submit требует claimed, blocked или in_review")
    session = safe_session(args.session or meta.get("session"))
    branch = task_branch(path, meta)
    if meta.get("branch") != branch or _git(["branch", "--show-current"]) != branch:
        raise WorkflowError("рабочая ветка не соответствует task.branch")
    _clean()
    _git(["ls-files", "--error-unmatch", "--", session])
    sha = _git(["rev-parse", "HEAD"])
    remote = _git(["ls-remote", "--heads", "origin", f"refs/heads/{branch}"])
    if not remote or remote.split()[0] != sha:
        raise WorkflowError("HEAD не опубликован в origin; сначала push")
    url = args.pr or meta.get("pr")
    repo, pr = read_pr(url, branch)
    if pr.get("state") != "open" or pr.get("draft") is not False or pr["head"]["sha"] != sha:
        raise WorkflowError("submit требует открытый non-draft PR с текущим HEAD")
    check_ci(repo, sha)
    # Detect a new PR head arriving while checks were queried.
    _, current = read_pr(url, branch)
    if any(current.get(key) != pr.get(key) for key in ("head", "base", "state", "draft")):
        raise WorkflowError("PR изменился во время проверки; повтори submit")
    meta.update(status="in_review", session=session, pr=url, validated_head_sha=sha)
    meta.pop("blocked_reason", None)
    save_transition(path, meta, body)
    print(f"{args.task} → in_review; проверен SHA {sha}; после commit/push проверь CI нового SHA")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    if args.value == "in_review":
        return cmd_submit(args)
    if args.value == "done":
        if args.pr or args.session:
            raise WorkflowError("done использует опубликованные PR/session из metadata")
        return cmd_done(args)
    path = find_task(args.task)
    meta, body = read_frontmatter(path)
    previous = str(meta.get("status"))
    allowed = {
        "open": {"open", "blocked"},
        "claimed": {"claimed", "blocked"},
        "in_review": {"claimed", "blocked"},
        "blocked": {"blocked", "claimed" if meta.get("branch") else "open"},
        "done": set(),
    }
    if args.value not in allowed.get(previous, set()):
        raise WorkflowError(
            f"недопустимый переход {previous} → {args.value}; используй claim/submit/done"
        )
    if args.value == "blocked" and not (args.reason or "").strip():
        raise WorkflowError("для blocked обязателен непустой --reason")
    if args.session:
        meta["session"] = safe_session(args.session)
    if args.pr:
        read_pr(args.pr, str(meta.get("branch")))
        meta["pr"] = args.pr
    meta["status"] = args.value
    if args.value == "blocked":
        meta["blocked_reason"] = args.reason
    else:
        meta.pop("blocked_reason", None)
    save_transition(path, meta, body)
    print(f"{args.task} → {args.value}")
    return 0


def cmd_done(args: argparse.Namespace) -> int:
    path = find_task(args.task)
    meta, body = read_frontmatter(path)
    if meta.get("status") not in {"in_review", "done"}:
        raise WorkflowError("done требует in_review (или повторную проверку done)")
    safe_session(meta.get("session"))
    branch = task_branch(path, meta)
    if meta.get("branch") != branch:
        raise WorkflowError("task.branch не соответствует задаче")
    _, pr = read_pr(meta.get("pr"), branch)
    merge = pr.get("merge_commit_sha")
    if (
        pr.get("state") != "closed"
        or not pr.get("merged_at")
        or not isinstance(merge, str)
        or not re.fullmatch(r"[0-9a-f]{40}", merge)
    ):
        raise WorkflowError("done требует реально merged PR с merge commit")
    meta.update(status="done", merge_commit=merge)
    meta.pop("blocked_reason", None)
    save_transition(path, meta, body)
    print(f"{args.task} → done, merge {merge}")
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    AUDITS_DIR.mkdir(parents=True, exist_ok=True)
    today = dt.date.today().isoformat()
    slug = slugify(args.section)
    report = AUDITS_DIR / f"AUDIT-{today}-{slug}.md"
    tmpl = TEMPLATES_DIR / "audit.md"
    content = tmpl.read_text(encoding="utf-8") if tmpl.exists() else "# AUDIT\n"
    content = content.replace("YYYY-MM-DD", today).replace("<раздел / майлстоун>", args.section)
    report.write_text(content, encoding="utf-8")
    # сопутствующий аудит-таск
    ns = argparse.Namespace(
        title=f"Аудит: {args.section}",
        slug=None,
        milestone=args.milestone or "",
        adr="",
        area="audit",
        depends=None,
    )
    cmd_new(ns)
    print(f"создан отчёт {report.relative_to(ROOT)}")
    return 0


def cmd_validate(_: argparse.Namespace) -> int:
    errors: list[str] = []
    seen: set[str] = set()
    ids: set[str] = {str(t.get("id")) for t in load_tasks()}
    for path in iter_task_files():
        rel = path.relative_to(ROOT)
        meta, _body = read_frontmatter(path)
        tid = str(meta.get("id", ""))
        if not TASK_RE.match(tid):
            errors.append(f"{rel}: невалидный id {tid!r}")
            continue
        valid_name = path.stem.startswith(tid + "-") and bool(path.stem[len(tid) + 1 :])
        if not valid_name:
            errors.append(f"{rel}: имя файла должно быть {tid}-slug.md")
        if tid in seen:
            errors.append(f"{rel}: дублирующийся id {tid}")
        seen.add(tid)
        status = str(meta.get("status", ""))
        if status not in ALLOWED_STATUS:
            errors.append(f"{rel}: статус {status!r} не из {ALLOWED_STATUS}")
        area = str(meta.get("area", ""))
        if area and area not in ALLOWED_AREA:
            errors.append(f"{rel}: область {area!r} не из {ALLOWED_AREA}")
        branch = meta.get("branch")
        if (
            branch
            and (not valid_name or branch != task_branch(path, meta))
            and not (
                meta.get("status") == "done"
                and not meta.get("validated_head_sha")
                and LEGACY_FIELDS.get(tid, {}).get("branch") == branch
            )
        ):
            errors.append(f"{rel}: branch не соответствует task id/slug")
        for field in ("validated_head_sha", "merge_commit"):
            if meta.get(field) and not re.fullmatch(r"[0-9a-f]{40}", str(meta[field])):
                errors.append(f"{rel}: неверный SHA в {field}")
        deps = meta.get("depends_on", []) or []
        if not isinstance(deps, list):
            errors.append(f"{rel}: depends_on должен быть списком")
            deps = []
        for dep in deps:
            if dep == tid:
                errors.append(f"{rel}: самозависимость {tid}")
            if str(dep) not in ids:
                errors.append(f"{rel}: depends_on ссылается на несуществующий {dep}")
        if status in {"in_review", "done"}:
            try:
                safe_session(meta.get("session"))
            except WorkflowError as exc:
                legacy = LEGACY_FIELDS.get(tid, {}).get("session")
                if not (
                    status == "done"
                    and not meta.get("validated_head_sha")
                    and legacy
                    and meta.get("session") == legacy
                    and (ROOT / str(legacy)).resolve().is_relative_to(ROOT.resolve())
                    and (ROOT / str(legacy)).is_file()
                ):
                    errors.append(f"{rel}: {exc}")
        if status == "blocked" and not meta.get("blocked_reason"):
            errors.append(f"{rel}: status=blocked без blocked_reason")
    graph = {str(t.get("id")): t.get("depends_on", []) for t in load_tasks()}
    visited: set[str] = set()
    active: set[str] = set()

    def visit(tid: str) -> None:
        if tid in active:
            errors.append(f"цикл depends_on: {tid}")
            return
        if tid in visited:
            return
        active.add(tid)
        dependencies = graph.get(tid)
        if isinstance(dependencies, list):
            for dependency in dependencies:
                visit(str(dependency))
        active.remove(tid)
        visited.add(tid)

    for tid in graph:
        visit(tid)
    # свежесть INDEX
    current = INDEX_FILE.read_text(encoding="utf-8") if INDEX_FILE.exists() else ""
    if current != render_index():
        errors.append("handoff/INDEX.md устарел — запусти: python scripts/handoff.py board")
    if errors:
        print("VALIDATE: FAIL")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"VALIDATE: OK ({len(seen)} задач)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="handoff", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    pn = sub.add_parser("new", help="создать задачу")
    pn.add_argument("--title", required=True)
    pn.add_argument("--slug", default=None)
    pn.add_argument("--milestone", default=None)
    pn.add_argument("--adr", default=None)
    pn.add_argument("--area", default="code", choices=ALLOWED_AREA)
    pn.add_argument("--depends", default=None, help="через запятую: TASK-0001,TASK-0002")
    pn.set_defaults(func=cmd_new)

    pl = sub.add_parser("list", help="список задач")
    pl.add_argument("--status", default=None, choices=ALLOWED_STATUS)
    pl.add_argument("--milestone", default=None)
    pl.set_defaults(func=cmd_list)

    pb = sub.add_parser("board", help="пересобрать INDEX.md")
    pb.set_defaults(func=cmd_board)

    pc = sub.add_parser("claim", help="взять задачу в работу")
    pc.add_argument("task")
    pc.add_argument("--owner", default=None)
    pc.add_argument(
        "--no-git", action="store_true", help="устарело: отклоняется, обход git запрещён"
    )
    pc.set_defaults(func=cmd_claim)

    ps = sub.add_parser("status", help="сменить статус")
    ps.add_argument("task")
    ps.add_argument("value", choices=ALLOWED_STATUS)
    ps.add_argument("--reason", default=None, help="для status=blocked")
    ps.add_argument("--session", default=None)
    ps.add_argument("--pr", default=None)
    ps.set_defaults(func=cmd_status)

    submit = sub.add_parser("submit", help="проверить PR/CI текущего SHA и сдать на review")
    submit.add_argument("task")
    submit.add_argument("--pr", required=True)
    submit.add_argument("--session", required=True)
    submit.set_defaults(func=cmd_submit)

    pd = sub.add_parser("done", help="подтвердить merge через GitHub")
    pd.add_argument("task")
    pd.set_defaults(func=cmd_done)

    pa = sub.add_parser("audit", help="скелет аудита + аудит-таск")
    pa.add_argument("--section", required=True)
    pa.add_argument("--milestone", default=None)
    pa.set_defaults(func=cmd_audit)

    pv = sub.add_parser("validate", help="валидация задач для CI")
    pv.set_defaults(func=cmd_validate)

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except (WorkflowError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
