"""Portable paired-release control. No deploy credentials, bootstrap or automatic replay."""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.release_lib.build import prepare
from scripts.release_lib.bundle import Bundle
from scripts.release_lib.contracts import (
    Backup,
    Plan,
    ReleaseError,
    Verification,
    canonical,
    load_json,
)
from scripts.release_lib.profile import Target
from scripts.release_lib.transport import (
    Applying,
    Dumping,
    Observing,
    OperationUnknownError,
    Planning,
    Request,
    Resuming,
    Reverting,
    rpc,
)

ROOT = Path(__file__).resolve().parents[1]


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    commands = result.add_subparsers(dest="operation", required=True)
    build = commands.add_parser("prepare")
    build.add_argument("--source-sha", required=True)
    build.add_argument("--output", type=Path, required=True)
    build.add_argument("--platform", choices=("linux/amd64", "linux/arm64"), required=True)
    build.add_argument("--builder", required=True)
    build.add_argument("--previous", type=Path, action="append", default=[])
    build.add_argument("--contract-evidence", required=True)
    verify = commands.add_parser("verify-artifact")
    verify.add_argument("--bundle", type=Path, required=True)
    verify.add_argument("--sandbox-profile", type=Path, required=True)
    for name in (
        "plan",
        "preflight",
        "backup",
        "apply",
        "status",
        "recover",
        "resume",
        "rollback-app",
    ):
        sub = commands.add_parser(name)
        sub.add_argument("--target-profile", type=Path, required=True)
        if name in ("plan", "preflight", "apply"):
            sub.add_argument("--bundle", type=Path, required=True)
            sub.add_argument("--verification", type=Path, required=True)
        if name in ("backup", "apply"):
            sub.add_argument("--plan", type=Path, required=True)
        if name in ("status", "recover", "resume", "rollback-app"):
            sub.add_argument("--run", required=True)
        if name == "backup":
            sub.add_argument("--output", type=Path, required=True)
            sub.add_argument("--run", default=None)
            sub.add_argument("--ack", choices=("manual",), required=True)
        if name == "apply":
            sub.add_argument("--backup", type=Path, required=True)
            sub.add_argument("--ack", choices=("maintenance",), required=True)
        if name == "resume":
            sub.add_argument("--expect-state", required=True)
            sub.add_argument("--renewal", type=Path)
            sub.add_argument("--ack", choices=("reviewed",), required=True)
        if name == "rollback-app":
            sub.add_argument("--to", required=True)
            sub.add_argument("--ack", choices=("reviewed",), required=True)
    return result


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.operation == "prepare":
        bundle = prepare(
            ROOT,
            args.source_sha,
            args.output,
            args.platform,
            args.builder,
            tuple(Bundle.open(p) for p in args.previous),
            args.contract_evidence,
        )
        value = {"release": bundle.manifest.release, "bundle": str(bundle.root)}
    elif args.operation == "verify-artifact":
        from scripts.release_lib.sandbox import SandboxSpec, verify_artifact

        value = verify_artifact(
            Bundle.open(args.bundle), ROOT, SandboxSpec.read(load_json(args.sandbox_profile))
        ).data()
    else:
        target = Target.read(load_json(args.target_profile))
        bundle = None
        if args.operation in ("plan", "preflight", "apply"):
            bundle = Bundle.open(args.bundle)
            evidence = Verification.read(load_json(args.verification))
            evidence.matches(bundle.manifest, target.agent_source)
        if args.operation in ("plan", "preflight"):
            body = Planning(bundle.manifest, evidence)
        elif args.operation == "backup":
            body = Dumping(
                "manual",
                Plan.read(load_json(args.plan)),
                args.run or uuid.uuid4().hex,
                str(args.output),
            )
        elif args.operation == "apply":
            body = Applying(
                "maintenance",
                bundle.manifest,
                evidence,
                Plan.read(load_json(args.plan)),
                Backup.read(load_json(args.backup)),
            )
        elif args.operation == "resume":
            body = Resuming(
                "reviewed",
                args.run,
                args.expect_state,
                Backup.read(load_json(args.renewal)) if args.renewal else None,
            )
        elif args.operation == "rollback-app":
            body = Reverting("reviewed", args.run, args.to)
        else:
            body = Observing(args.run)
        value = rpc(
            Request(1, args.operation, target, body),
            ROOT,
            bundle if args.operation == "apply" else None,
            timeout=1800 if args.operation in ("apply", "resume", "rollback-app") else 900,
        )
    sys.stdout.buffer.write(canonical(value) + b"\n")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except OperationUnknownError as exc:
        sys.stdout.write(json.dumps({"error": str(exc), "state": "UNKNOWN", "run": exc.run}) + "\n")
        raise SystemExit(1) from None
    except ReleaseError as exc:
        sys.stdout.write(json.dumps({"error": str(exc), "state": "UNKNOWN"}) + "\n")
        raise SystemExit(1) from None
    except Exception:
        sys.stdout.write(
            json.dumps({"error": "release_operation_failed", "state": "UNKNOWN"}) + "\n"
        )
        raise SystemExit(1) from None
