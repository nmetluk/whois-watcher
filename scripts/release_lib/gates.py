"""Source authorization and receipt binding are separate from artifact rehearsal."""

from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from scripts.release_lib.bundle import Bundle, file_hash
from scripts.release_lib.contracts import (
    Backup,
    Database,
    Plan,
    Verification,
    digest,
    require,
    timestamp,
)

REPOSITORY = "nmetluk/whois-watcher"
CORE_CHECKS = (
    "Lint, type-check, tests",
    "WebApp build",
    "Validate handoff tasks",
    "Release contract",
)


class SourceGate:
    def api(self, path: str) -> object:
        result = subprocess.run(
            ["gh", "api", f"repos/{REPOSITORY}/{path}"],
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
        )
        return json.loads(result.stdout)

    def shipping(self, source: str) -> None:
        compare = self.api(f"compare/{source}...main")
        require(
            isinstance(compare, dict) and compare.get("status") in ("ahead", "identical"),
            "source_not_main",
        )
        prs = self.api(f"commits/{source}/pulls")
        require(
            isinstance(prs, list)
            and any(
                isinstance(p, dict)
                and p.get("merged_at")
                and isinstance(p.get("base"), dict)
                and p["base"].get("ref") == "main"
                for p in prs
            ),
            "source_not_approved_merged",
        )
        response = self.api(f"commits/{source}/check-runs?per_page=100")
        require(
            isinstance(response, dict) and isinstance(response.get("check_runs"), list),
            "source_checks",
        )
        newest = {}
        for check in response["check_runs"]:
            if isinstance(check, dict) and check.get("name") in CORE_CHECKS:
                name = check["name"]
                require(
                    check.get("head_sha") == source
                    and (
                        isinstance(check.get("id"), int) and not isinstance(check.get("id"), bool)
                    ),
                    "source_check_identity",
                )
                if name not in newest or newest[name]["id"] < check["id"]:
                    newest[name] = check
        require(
            set(newest) == set(CORE_CHECKS)
            and all(
                c.get("conclusion") == "success" and c.get("status") == "completed"
                for c in newest.values()
            ),
            "source_checks",
        )


def verification(bundle: Bundle, receipt: Verification, control: str) -> None:
    receipt.matches(bundle.manifest, control)


def backup(
    receipt: Backup,
    plan: Plan,
    run: str,
    database: Database,
    previous: str,
    toc: str,
    now: datetime | None = None,
) -> None:
    receipt.validate()
    require(
        (receipt.plan, receipt.run, receipt.database, receipt.previous)
        == (plan.identity, run, database, previous),
        "backup_binding",
    )
    moment = now or datetime.now(UTC)
    age = (moment - timestamp(receipt.completed)).total_seconds()
    require(0 <= age <= 3600, "backup_stale")
    path = Path(receipt.path)
    require(path.is_absolute() and not path.is_symlink() and path.is_file(), "backup_file")
    require(
        path.stat().st_size == receipt.size and file_hash(path) == receipt.sha256, "backup_hash"
    )
    require(bool(toc.strip()) and digest(toc.encode()) == receipt.toc, "backup_toc")
