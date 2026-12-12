"""Private fixed Linux agent; bootstrapping/installing this agent is a separate task."""

from __future__ import annotations

import signal
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.release_lib.bundle import Bundle, Preview
from scripts.release_lib.contracts import Deadlines, Plan, ReleaseError, canonical, digest, require
from scripts.release_lib.engine import Engine
from scripts.release_lib.gates import SourceGate
from scripts.release_lib.native import Native
from scripts.release_lib.state import Store
from scripts.release_lib.transport import (
    Applying,
    Dumping,
    Observing,
    Planning,
    Request,
    Resuming,
    Reverting,
    agent_hash,
    read_json,
    receive,
)

ROOT = Path(__file__).resolve().parents[1]


def emit(value: object) -> None:
    sys.stdout.buffer.write(canonical(value) + b"\n")
    sys.stdout.buffer.flush()


def main() -> int:
    require(sys.platform == "linux", "agent_linux_only")
    if sys.argv[1:]:
        require(len(sys.argv) == 3 and sys.argv[1] == "--restore-profile", "agent_arguments")
        from scripts.release_lib.drill_rpc import entry

        return entry(Path(sys.argv[2]))
    request = Request.read(read_json(sys.stdin.buffer))
    target = request.target
    require(Path(target.agent).resolve() == Path(__file__).resolve(), "agent_path")
    require(agent_hash(ROOT) == target.agent_hash, "agent_hash")
    require((ROOT / "CONTROL_SOURCE").read_text().strip() == target.agent_source, "agent_source")
    # Readonly commands must not create even an empty state hierarchy.
    require(
        Path(target.state).is_dir()
        and (Path(target.state) / "runs").is_dir()
        and (Path(target.state) / "current.json").is_file(),
        "unmanaged_target",
    )
    store = Store(Path(target.state))
    ops = Native(target, store)
    engine = Engine(store, ops, SourceGate())
    body = request.body
    if isinstance(body, Planning):
        preview = Preview(store.root, body.manifest)
        body.verification.matches(body.manifest, target.agent_source)
        ops.preflight(preview)
        from scripts.release_lib.runtime import engine as observed_engine

        require(observed_engine() == body.verification.image_proof.engine, "unverified_engine")
        current = store.current()
        plan = Plan(
            1,
            body.manifest.release,
            target.id,
            current.release,
            ops.database(),
            ops.inventory(),
            digest(canonical(body.verification.data())),
            target.agent_source,
            Deadlines(1800, 900, 600, 300, 90, 120),
            body.manifest.runtime_identity,
            body.verification.image_proof.engine,
        )
        emit(plan.data())
    elif isinstance(body, Dumping):
        store.path(body.run)  # strict UUID before creating a dump pathname
        require(
            body.plan.target == target.id and body.plan.control_source == target.agent_source,
            "backup_plan",
        )
        if store.path(body.run).exists():
            existing = store.read(body.run)
            require(existing.plan == body.plan, "backup_plan")
            store.assert_recoverable(existing)
            require(ops.children_stopped(existing), "child_alive")
        else:
            require(
                store.current().release == body.plan.previous
                and ops.inventory() == body.plan.inventory,
                "backup_plan",
            )
        snapshot = ops.backup(body.plan, Path(body.output), body.run)
        emit(snapshot.data())
    elif isinstance(body, Applying):
        from scripts.release_lib.runtime import engine as observed_engine

        require(observed_engine() == body.plan.engine, "unverified_engine")
        preview = Preview(store.root, body.manifest)
        run = engine.begin(body.plan, body.verification, body.backup, preview)
        # Initial backup and source checks succeeded under the durable run lock.
        run = store.advance(run, "PREPARED", action="stage")
        emit({"stage": "receive", "run": run.id})
        incoming = store.root / "incoming"
        require(not incoming.is_symlink(), "unsafe_state")
        incoming.mkdir(mode=0o700, exist_ok=True)

        def transfer_timeout(signum: int, frame: object) -> None:
            raise ReleaseError("transport_outcome_unknown")

        previous_alarm = signal.signal(signal.SIGALRM, transfer_timeout)
        signal.setitimer(signal.ITIMER_REAL, run.plan.deadlines.transfer)
        try:
            bundle = receive(sys.stdin.buffer, body.manifest, incoming / run.id)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous_alarm)
        run = store.advance(run, "PREPARED", action=None)
        result = engine.drive(run, bundle)
        emit({"run": result.id, "state": result.state})
    elif isinstance(body, Observing | Resuming | Reverting):
        run = store.read(body.run)
        if request.operation == "status":
            emit(
                {
                    "run": run.id,
                    "state": run.state,
                    "action": run.action,
                    "sequence": run.sequence,
                    "current": store.current().data(),
                }
            )
            return 0
        store.assert_recoverable(run)
        require(ops.children_stopped(run), "child_alive")
        staged = store.root / "bundles" / run.plan.release[7:]
        require((staged / "manifest.json").is_file(), "artifact_stage_incomplete")
        bundle = Bundle.open(staged)
        require(bundle.manifest == run.manifest, "run_artifact")
        if request.operation == "recover":
            emit({"run": run.id, "observed": engine.recover(run, bundle)})
        elif isinstance(body, Resuming):
            result = engine.resume(run, bundle, body.expected, body.renewal)
            emit({"run": result.id, "state": result.state})
        else:
            require(isinstance(body, Reverting), "operation_body")
            result = engine.rollback(run, bundle, body.previous)
            emit({"run": result.id, "state": result.state})
    return 0


if __name__ == "__main__":

    def interrupted(signum: int, frame: object) -> None:
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGHUP, interrupted)
    try:
        raise SystemExit(main())
    except ReleaseError as exc:
        emit({"error": str(exc), "state": "HOLD"})
        raise SystemExit(1) from None
    except Exception:
        emit({"error": "agent_operation_failed", "state": "UNKNOWN"})
        raise SystemExit(1) from None
