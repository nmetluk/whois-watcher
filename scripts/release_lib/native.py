"""Linux target adapter. All mutations are fixed argv actions behind Engine gates."""

from __future__ import annotations

import dataclasses
import json
import os
import re
import shutil
import stat
import subprocess
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from scripts.release_lib.bundle import Bundle, file_hash
from scripts.release_lib.contracts import (
    MAX_JSON,
    Backup,
    Database,
    Plan,
    ProbeMetadata,
    ProbeNegative,
    ProbeSnapshot,
    ReleaseError,
    RoleProof,
    canonical,
    digest,
    probe_packet,
    require,
    unique,
    utc_now,
)
from scripts.release_lib.profile import Target
from scripts.release_lib.runner import Runner
from scripts.release_lib.runtime import attest
from scripts.release_lib.runtime import engine as observed_engine
from scripts.release_lib.state import (
    Action,
    Child,
    Run,
    Store,
    atomic,
    process_identity,
)
from scripts.release_lib.state import (
    gate as set_gate,
)

ROLES = ("bot", "worker", "scheduler")


def dump_identity(text: str, expected: Database) -> str:
    versions = re.findall(
        r"^WW_PG_DUMP_VERSION=(pg_dump \(PostgreSQL\) 16\.[^\r\n]+)$", text, re.MULTILINE
    )
    require(len(versions) == 1, "backup_tool")
    identities = re.findall(r"^WW_PG_DUMP_DATABASE=(.+)$", text, re.MULTILINE)
    require(len(identities) == 1, "backup_source_identity")
    require(
        Database.read(json.loads(identities[0], object_pairs_hook=unique)) == expected,
        "backup_source_identity",
    )
    return versions[0]


def readonly(args: list[str], timeout: float = 30) -> bytes:
    # No raw stderr/secret-bearing inspect/config response is printed by the CLI.
    result = subprocess.run(args, check=True, capture_output=True, timeout=timeout)
    require(len(result.stdout) <= 16 * 1024**2, "native_output_cap")
    return result.stdout


@dataclasses.dataclass(frozen=True)
class _ProbeExchange:
    snapshot: dict[str, object] | None = dataclasses.field(default=None, repr=False)
    negative: ProbeNegative | None = None
    error: ReleaseError | None = None
    timed_out: bool = False


def _read_probe(container: str, timeout: float) -> _ProbeExchange:
    # The throwing controller frame receives strict records and closed labels only.
    from scripts.release_lib.probe_observation import probe_failure

    try:
        raw = readonly(
            ["docker", "exec", container, "python", "-m", "src.release_probe"], timeout=timeout
        )
    except subprocess.TimeoutExpired:
        return _ProbeExchange(timed_out=True)
    except ReleaseError as error:
        return _ProbeExchange(error=probe_failure(error, 0, b"", b"", oversize=True))
    except subprocess.CalledProcessError as process:
        output, stderr, status = process.output or b"", process.stderr or b"", process.returncode
        try:
            rejection = ProbeNegative.packet(output, status)
        except ReleaseError as error:
            return _ProbeExchange(error=probe_failure(error, status, output, stderr))
        if status == 2:
            return _ProbeExchange(
                error=probe_failure(
                    ReleaseError("readiness_fatal"), status, output, stderr, accepted=True
                )
            )
        return _ProbeExchange(negative=rejection)
    try:
        return _ProbeExchange(snapshot=ProbeSnapshot.read(probe_packet(raw)).data())
    except ReleaseError as error:
        return _ProbeExchange(error=probe_failure(error, 0, raw, b""))


class Native:
    def __init__(self, target: Target, store: Store) -> None:
        self.target, self.store = target, store
        self.base = ["docker", "compose", "-p", target.project, "-f", target.compose]

    def compose(self, bundle: Bundle | None = None) -> list[str]:
        if bundle is None:
            return self.base
        from scripts.release_lib.compose import override

        path = self.store.root / "overrides" / (bundle.manifest.release[7:] + ".yaml")
        root = self.store.root / "bundles" / bundle.manifest.release[7:]
        require(
            path.is_file()
            and not path.is_symlink()
            and path.read_bytes() == override(bundle, root),
            "compose_override_changed",
        )
        return [*self.base, "-f", str(path)]

    def helper_compose(self, bundle: Bundle, operation: str) -> list[str]:
        # Shipping composition/validation is unchanged. Only the closed fresh-owned
        # adapter selects its own separately compiled helper resource allocation.
        return self.compose(bundle)

    def observe_helper(self, item: dict, operation: str) -> None:
        """Fresh-owned adapter records actual caps; no shipping resource policy."""

    def containers(self, service: str, *, deadline: float | None = None) -> list[dict]:
        def read(args: list[str]) -> bytes:
            remaining = 30.0 if deadline is None else min(30, deadline - time.monotonic())
            require(remaining > 0, "readiness_timeout")
            result = readonly(args, timeout=remaining)
            require(deadline is None or time.monotonic() < deadline, "readiness_timeout")
            return result

        raw = read([*self.base, "ps", "--all", "--quiet", service]).decode().split()
        if not raw:
            return []
        values = json.loads(read(["docker", "inspect", *raw]))
        roles = []
        for item in values:
            labels = item["Config"]["Labels"]
            require(
                labels.get("com.docker.compose.project") == self.target.project
                and labels.get("com.docker.compose.service") == service,
                "container_ownership",
            )
            oneoff = labels.get("com.docker.compose.oneoff")
            require(oneoff in ("True", "False"), "compose_oneoff_label")
            if oneoff == "True":
                from scripts.release_lib.contracts import Manifest, hash_value, load_json

                require(not item["State"]["Running"], "oneoff_writer_alive")
                release = labels.get("ww.release.id")
                require(isinstance(release, str), "unmanaged_oneoff")
                hash_value(release)
                manifest = Manifest.read(
                    load_json(self.store.root / "bundles" / release[7:] / "manifest.json")
                )
                require(
                    manifest.release == release and item["Image"] == manifest.runtime_identity.id,
                    "oneoff_image",
                )
                continue
            roles.append(item)
        return roles

    def one(self, service: str, *, deadline: float | None = None) -> dict:
        values = (
            self.containers(service)
            if deadline is None
            else self.containers(service, deadline=deadline)
        )
        require(len(values) == 1, "service_inventory")
        return values[0]

    def inventory(self) -> str:
        config = json.loads(readonly([*self.base, "config", "--format", "json"]))
        require(set(ROLES) <= set(config["services"]), "compose_roles")
        # Never hash env/secret values or emit full effective Compose/inspect data.
        values = {}
        for service in (*ROLES, "postgres", "redis"):
            item = self.one(service)
            values[service] = {
                "id": item["Id"],
                "image": item["Image"],
                "mounts": [
                    {k: m.get(k) for k in ("Type", "Name", "Source", "Destination", "RW")}
                    for m in item["Mounts"]
                ],
                "networks": sorted(item["NetworkSettings"]["Networks"]),
                "ports": item["HostConfig"]["PortBindings"],
            }
        values["engine"] = observed_engine().data()
        values["target"] = self.target.data()
        values["base"] = file_hash(Path(self.target.compose))
        values["nginx"] = file_hash(Path(self.target.nginx_config))
        values["index"] = file_hash(Path(self.target.static) / "index.html")
        return digest(canonical(values))

    def repository(self):
        import runpy

        root = Path(__file__).resolve().parents[2]
        # Fixed reviewed stdlib repository file; no arbitrary path from request.
        repository = runpy.run_path(str(root / "src/db/repositories/release_operational.py"))[
            "OperationalRepository"
        ]
        container = self.one("postgres")
        environment = dict(v.split("=", 1) for v in container["Config"]["Env"] if "=" in v)
        user = environment.get("POSTGRES_USER", "postgres")
        database = environment.get("POSTGRES_DB", user)
        prefix = ["docker", "exec", container["Id"], "psql", "-U", user, "-d", database]
        return repository(readonly, prefix)

    def freshness_cleared(self) -> bool:
        return self.repository().freshness_cleared()

    def metadata(self) -> dict:
        value = self.repository().metadata()
        require(isinstance(value, dict), "database_metadata")
        return value

    def database(self) -> Database:
        return Database.read(self.metadata()["database"])

    def toc(self, receipt: Backup) -> str:
        item = json.loads(readonly(["docker", "inspect", receipt.operation]))[0]
        labels = item["Config"]["Labels"]
        require(
            item["Id"] == receipt.operation
            and not item["State"]["Running"]
            and item["State"]["ExitCode"] == 0
            and labels.get("ww.release.backup") == receipt.run
            and labels.get("ww.release.plan") == receipt.plan,
            "backup_completion",
        )
        with Path(receipt.path).open("rb") as source:
            result = subprocess.run(
                [*self.base, "exec", "-T", "postgres", "pg_restore", "--list"],
                stdin=source,
                capture_output=True,
                check=True,
                timeout=30,
            )
        require(0 < len(result.stdout) <= 16 * 1024**2, "backup_toc")
        return result.stdout.decode()

    def backup(self, plan: Plan, output: Path, run: str) -> Backup:
        require(
            output.is_absolute() and not output.exists() and output.parent.is_dir(), "backup_output"
        )
        database = self.database()
        require(
            database.cluster == plan.database.cluster and database.name == plan.database.name,
            "database_changed",
        )
        started = utc_now()
        previous = self.store.bundle(self.store.current().release)
        operation = "backup_" + uuid.uuid4().hex
        name = "ww-release-" + run + "-" + operation
        args = [
            *self.helper_compose(previous, operation),
            "run",
            "--no-deps",
            "--no-tty",
            "--pull",
            "never",
            "--name",
            name,
            "--label",
            "ww.release.backup=" + run,
            "--label",
            "ww.release.run=" + run,
            "--label",
            "ww.release.plan=" + plan.identity,
            "--entrypoint",
            "python",
            "-e",
            "WW_RELEASE_MANIFEST=",
            "-e",
            "WW_RELEASE_DIR=",
            "-e",
            "WW_RELEASE_ROLE=",
            "-e",
            "WW_RELEASE_ID=",
            "bot",
            "-m",
            "src.release_probe",
            "dump",
        ]
        limit = min(16 * 1024**3, shutil.disk_usage(output.parent).free - 2 * 1024**3)
        require(limit > 0, "space_insufficient")
        Runner(self.store, run).execute(
            args,
            operation,
            plan.deadlines.backup,
            container=name,
            stdout=output,
            limit=limit,
            capture=False,
        )
        item = json.loads(readonly(["docker", "inspect", name]))[0]
        require(
            not item["State"]["Running"] and item["State"]["ExitCode"] == 0,
            "backup_outcome_unknown",
        )
        self.observe_helper(item, operation)
        errors = self.store.runs / (run + "-" + operation + ".stderr")
        version = dump_identity(errors.read_text(), database)
        require(database == self.database(), "backup_source_identity")
        with output.open("rb") as file:
            os.fsync(file.fileno())
        receipt = Backup(
            1,
            plan.identity,
            run,
            database,
            plan.previous,
            str(output),
            file_hash(output),
            output.stat().st_size,
            started,
            utc_now(),
            digest(b"pending"),
            item["Id"],
            version,
            "pg_dump-custom",
        )
        return dataclasses.replace(receipt, toc=digest(self.toc(receipt).encode()))

    def children_stopped(self, run: Run) -> bool:
        for path in self.store.runs.glob(run.id + "-*.child.json"):
            from scripts.release_lib.contracts import load_json

            child = Child.read(load_json(path))
            if process_identity(child.pid) == child.start:
                return False
            if child.container is not None:
                result = json.loads(readonly(["docker", "inspect", child.container]))[0]
                require(
                    result["Config"]["Labels"].get("ww.release.run") == run.id, "child_ownership"
                )
                if result["State"]["Running"]:
                    return False
        return True

    def stage(self, run: Run, bundle: Bundle) -> None:
        require(observed_engine() == run.plan.engine, "unverified_engine")
        root = self.store.root / "bundles" / bundle.manifest.release[7:]
        require(not root.parent.is_symlink(), "unsafe_state")
        root.parent.mkdir(mode=0o700, exist_ok=True)
        if root.exists():
            require(Bundle.open(root).manifest == bundle.manifest, "stage_manifest")
            # Known bytes are independently re-attested below. A failed/missing
            # daemon proof does NOT select a second import as an exception fallback.
        else:
            bundle.stage(root)
            Runner(self.store, run.id).execute(
                ["docker", "load", "--input", str(root / "backend.oci.tar")],
                "load",
                run.plan.deadlines.transfer,
            )
        proof = attest(
            bundle.oci,
            bundle.manifest.payload.source,
            bundle.manifest.payload.identity,
            bundle.manifest.archive,
            run.plan.deadlines.transfer,
        )
        require(
            proof.runtime_identity == run.plan.runtime_identity and proof.engine == run.plan.engine,
            "runtime_plan",
        )
        atomic(self.store.runs / (run.id + "-image-proof.json"), proof.data())
        from scripts.release_lib.compose import validate
        from scripts.release_lib.state import atomic_bytes

        (root / "manifest.json").chmod(0o644)
        data = validate(self.base, bundle, root)
        overrides = self.store.root / "overrides"
        require(not overrides.is_symlink(), "unsafe_state")
        overrides.mkdir(mode=0o700, exist_ok=True)
        atomic_bytes(overrides / (bundle.manifest.release[7:] + ".yaml"), data)
        self._assets(bundle, activate=False)
        # Preserve original metadata observation across the stopped-writer phase.
        atomic(self.store.runs / (run.id + "-database.json"), self.database().data())
        data = {s: self.one(s)["Id"] for s in ("postgres", "redis")}
        atomic(self.store.runs / (run.id + "-data.json"), data)

    def _assets(self, bundle: Bundle, activate: bool) -> None:
        from scripts.release_lib.assets import publish

        publish(
            bundle.root / "frontend",
            Path(self.target.static),
            bundle.manifest.payload.files,
            activate,
        )

    def execute(self, action: Action, run: Run, bundle: Bundle) -> None:
        require(observed_engine() == run.plan.engine, "unverified_engine")
        from scripts.release_lib.smoke import Smoke

        smoke = Smoke(self.target, bundle, self.store, run.id)
        runner = Runner(self.store, run.id)
        if action == "stage":
            self.stage(run, bundle)
        elif action == "gate_on":
            gate = Path(self.target.gate)
            require(
                gate.parent.is_dir() and gate.parent.stat().st_mode & 0o022 == 0, "gate_permissions"
            )
            set_gate(gate, True)
            smoke.maintenance()
        elif action == "stop":
            for role in ROLES:
                runner.execute(
                    [*self.base, "stop", "--timeout", str(run.plan.deadlines.stop), role],
                    "stop_" + role,
                    run.plan.deadlines.stop + 5,
                )
            require(self._stopped(), "writers_alive")
        elif action in ("migrate", "reset"):
            require(self._stopped() and Path(self.target.gate).exists(), "writers_alive")
            head = self.database().head
            if action == "migrate" and head == bundle.manifest.payload.schema_head:
                require(
                    self._schema_container(run, bundle, "schema", "schema") is not None,
                    "schema_profile",
                )
            elif action == "migrate":
                require(head in bundle.manifest.payload.predecessors, "schema_predecessor")
                self._schema_container(run, bundle, "migration", "upgrade")
                self._schema_container(run, bundle, "schema", "schema")
            elif run.reset_required:
                self._schema_container(run, bundle, "reset", "invalidate-freshness")
        elif action in ("workers", "bot"):
            roles = ("worker", "scheduler") if action == "workers" else ("bot",)
            runner.execute(
                [
                    *self.compose(bundle),
                    "up",
                    "-d",
                    "--no-deps",
                    "--no-build",
                    "--pull",
                    "never",
                    *roles,
                ],
                action,
                run.plan.deadlines.stop,
            )
            self._readiness(roles, bundle, run.plan.deadlines.smoke)
        elif action == "static":
            self._assets(bundle, activate=True)
        elif action == "smoke":
            self._readiness(ROLES, bundle, run.plan.deadlines.smoke)
            smoke.assets()
        elif action == "gate_off":
            set_gate(Path(self.target.gate), False)
            try:
                smoke.opened()
            except BaseException:
                set_gate(Path(self.target.gate), True)
                raise
        else:
            raise ValueError("unsupported_action")

    def _stopped(self) -> bool:
        if any(len(self.containers(role)) != 1 for role in ROLES):
            return False
        return all(
            not i["State"]["Running"] and i["State"]["ExitCode"] != 137
            for r in ROLES
            for i in self.containers(r)
        )

    def _schema_container(self, run: Run, bundle: Bundle, operation: str, mode: str) -> dict | None:
        name = "ww-release-" + run.id + "-" + operation
        args = [
            *self.helper_compose(bundle, operation),
            "run",
            "--name",
            name,
            "--no-deps",
            "--no-tty",
            "--pull",
            "never",
            "--label",
            "ww.release.run=" + run.id,
            "--entrypoint",
            "python",
            "-e",
            "WW_RELEASE_MANIFEST=",
            "-e",
            "WW_RELEASE_DIR=",
            "-e",
            "WW_RELEASE_ROLE=",
            "-e",
            "WW_RELEASE_ID=",
            "bot",
        ]
        args += (
            ["-m", "alembic", "upgrade", bundle.manifest.payload.schema_head]
            if mode == "upgrade"
            else ["-m", "src.release_probe", mode]
        )
        raw = Runner(self.store, run.id).execute(
            args, operation, run.plan.deadlines.migration, container=name
        )
        item = json.loads(readonly(["docker", "inspect", name]))[0]
        require(
            not item["State"]["Running"]
            and item["State"]["ExitCode"] == 0
            and item["Image"] == bundle.manifest.runtime_identity.id,
            "schema_container",
        )
        self.observe_helper(item, operation)
        if mode != "upgrade":
            proof = ProbeMetadata.read(json.loads(raw, object_pairs_hook=unique))
            proof.matches(
                Database(
                    run.plan.database.cluster,
                    run.plan.database.name,
                    bundle.manifest.payload.schema_head,
                )
            )
            atomic(self.store.runs / (run.id + "-database.json"), proof.database.data())
            atomic(self.store.runs / (run.id + "-" + operation + ".json"), proof.data())
            return proof.data()
        return None

    def _readiness(
        self, roles: tuple[str, ...], bundle: Bundle, timeout: int, renew: bool = True
    ) -> tuple[dict[str, object], ...]:
        require(timeout > 0, "readiness_timeout")
        until = time.monotonic() + min(timeout, 120)
        attempts = {role: 0 for role in roles}  # Shared across BOTH frames.

        outcomes = {
            role: {kind: 0 for kind in ("starting", "busy", "managed_probe", "timeout", "success")}
            for role in roles
        }

        def fail(code: str) -> None:
            error = ReleaseError(code)
            # Controlled counts only: no payload, process argv, env, SQL or key material.
            error.add_note("Managed observation counts: " + json.dumps(outcomes, sort_keys=True))
            raise error

        def live(end: float) -> None:
            if time.monotonic() >= end:
                fail("readiness_timeout")

        def budget(pending: list[str] | tuple[str, ...]) -> None:
            if any(attempts[role] >= 3 for role in pending):
                fail("readiness_attempts")

        def sample(role: str, end: float) -> dict[str, object] | None:
            live(end)
            budget([role])
            item = self.one(role, deadline=end)
            container, image = item["Id"], item["Image"]
            running = item["State"]["Running"]
            same_release = item["Config"]["Labels"].get("ww.release.id") == bundle.manifest.release
            del item  # Daemon inspect has unrelated addresses, mounts and environment data.
            live(end)
            require(image == bundle.manifest.runtime_identity.id and same_release, "running_image")
            if not running:
                return None
            attempts[role] += 1  # Reserve BEFORE potentially FULL dispatch.
            exchange = _read_probe(container, min(10, end - time.monotonic()))
            live(end)  # A late operation/parse never becomes an admitted observation.
            if exchange.timed_out:
                outcomes[role]["timeout"] += 1
                return None  # Charged; does NOT establish remote exit/lock release.
            if exchange.error is not None:
                raise exchange.error
            if exchange.negative is not None:
                stage = exchange.negative.stage
                outcomes[role][stage] += 1
                if stage in ("starting", "busy"):
                    attempts[role] -= 1  # Only this certified NOT-FULL reservation is exempt.
                return None
            outcomes[role]["success"] += 1
            live(end)
            value = exchange.snapshot
            assert value is not None
            if not (
                value["role"] == role
                and value["release"] == bundle.manifest.release
                and value["source"] == bundle.manifest.payload.source
                and value["payload"] == bundle.manifest.payload.identity
                and value["schema"] == bundle.manifest.payload.schema_head
                and value["profile"] == bundle.manifest.payload.profile
            ):
                del value
                raise ReleaseError("readiness_identity")
            value.update(
                container=container,
                runtimeIdentity={
                    "adapter": bundle.manifest.runtime_identity.adapter,
                    "id": image,
                },
            )
            return value

        def frame(end: float) -> tuple[dict[str, object], ...]:
            values: dict[str, dict[str, object]] = {}
            while len(values) != len(roles):
                live(end)
                pending = [role for role in roles if role not in values]
                budget(pending)
                # Independent per-role observations share ONE absolute end; never
                # two controllers/full imports inside the SAME role. No nested retry.
                with ThreadPoolExecutor(max_workers=len(pending)) as pool:
                    futures = {role: pool.submit(sample, role, end) for role in pending}
                    for role in pending:
                        value = futures[role].result()
                        if value is not None:
                            values[role] = value
                live(end)
                pending = [role for role in roles if role not in values]
                if pending:
                    budget(pending)
                    time.sleep(min(1, max(0, end - time.monotonic())))
            live(end)
            result = tuple(values[role] for role in roles)
            keys = [v["health_key"] for v in result if v["role"] != "bot"]
            require(len(keys) == len(set(keys)), "shared_heartbeat")
            return result

        first = frame(until)  # Comparison baseline only; do not re-sample ready roles forever.
        if renew and any(role != "bot" for role in roles):
            budget(roles)
            renewal_end = min(until, time.monotonic() + 20)
            require(renewal_end - time.monotonic() > 6.1, "readiness_timeout")
            time.sleep(6.1)  # The existing >6s TTL wait is INSIDE the shared renewal window.
            second = frame(renewal_end)
            for old, current in zip(first, second, strict=True):
                require(
                    all(
                        old[k] == current[k]
                        for k in (
                            "role",
                            "container",
                            "runtimeIdentity",
                            "pid",
                            "start",
                            "nonce",
                            "health_key",
                        )
                    ),
                    "readiness_process_changed",
                )
            first = second
        live(until)
        return tuple({**v, "heartbeat_renewed": renew and v["role"] != "bot"} for v in first)

    def role_proofs(self, bundle: Bundle, timeout: int = 120) -> tuple[RoleProof, ...]:
        return tuple(RoleProof.read(value) for value in self._readiness(ROLES, bundle, timeout))

    def not_started(self, action: Action, run: Run, bundle: Bundle) -> bool:
        # A known old index is a proven not-switched static action. Do not infer
        # that migration/import or another external operation never ran from an
        # absent acknowledgement. Unknown bytes or a mixed live tuple stay HOLD.
        if action != "static":
            return False
        previous = self.store.bundle(run.plan.previous)
        if (
            not Path(self.target.gate).is_file()
            or file_hash(Path(self.target.static) / "index.html") != previous.manifest.payload.index
        ):
            return False
        require(self.data_unchanged(run), "data_service_recreated")
        self._readiness(ROLES, bundle, 10, renew=False)
        return True

    def migration_observed(self, run_id: str, bundle: Bundle) -> bool:
        require(bool(re.fullmatch(r"[0-9a-f]{32}", run_id)), "run_id")
        from scripts.release_lib.schema import PROFILE_DIGEST

        evidence = False
        for operation in ("migration", "schema"):
            path = self.store.runs / (run_id + "-" + operation + ".child.json")
            if path.exists():
                from scripts.release_lib.contracts import load_json

                child = Child.read(load_json(path))
                require(child.container is not None, "migration_identity")
                item = json.loads(readonly(["docker", "inspect", child.container]))[0]
                require(
                    item["Config"]["Labels"].get("ww.release.run") == run_id
                    and item["Image"] == bundle.manifest.runtime_identity.id,
                    "migration_identity",
                )
                evidence = evidence or (
                    not item["State"]["Running"] and item["State"]["ExitCode"] == 0
                )
        value = self.metadata()
        return (
            evidence
            and value["database"]["head"] == bundle.manifest.payload.schema_head
            and digest(canonical(value["profile"])) == PROFILE_DIGEST
        )

    def reset_observed(self, run: Run, bundle: Bundle) -> bool:
        from scripts.release_lib.contracts import load_json

        if not self._stopped() or not Path(self.target.gate).is_file():
            return False
        expected = Database(
            run.plan.database.cluster, run.plan.database.name, bundle.manifest.payload.schema_head
        )
        if self.database() != expected:
            return False
        if not run.reset_required:
            return True
        path = self.store.runs / (run.id + "-reset.json")
        if path.exists():
            proof = ProbeMetadata.read(load_json(path))
        else:
            # Lost controller acknowledgement: require the exact completed helper
            # AND its complete durable stdout, then reread live SQL. No mutation,
            # receipt rewrite or exception-based second reset is permitted here.
            marker = self.store.runs / (run.id + "-reset.child.json")
            if not marker.exists():
                return False
            child = Child.read(load_json(marker))
            require(child.container is not None, "reset_identity")
            item = json.loads(readonly(["docker", "inspect", child.container]))[0]
            require(
                item["Config"]["Labels"].get("ww.release.run") == run.id
                and item["Image"] == bundle.manifest.runtime_identity.id,
                "reset_identity",
            )
            if item["State"]["Running"] or item["State"]["ExitCode"] != 0:
                return False
            frame = self.store.runs / (run.id + "-reset.stdout")
            if not frame.exists():
                return False
            proof = ProbeMetadata.read(load_json(frame))
        proof.matches(expected)
        return proof.cleared and self.freshness_cleared()

    def _live_index(self, bundle: Bundle) -> bool:
        """Bounded local observation, never replay HTTP/static or spend FULL attempts."""
        path = Path(self.target.static) / "index.html"
        expected = next(item for item in bundle.manifest.payload.files if item.path == "index.html")
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, "rb") as source:
                before = os.fstat(source.fileno())
                if not stat.S_ISREG(before.st_mode) or before.st_size != expected.size:
                    return False
                html = source.read(MAX_JSON + 1)
                after = os.fstat(source.fileno())
            named = path.lstat()
        except OSError:
            return False  # Missing/unreadable/unsafe bytes cannot certify the live pair.
        return (
            len(html) == expected.size
            and len(html) <= MAX_JSON
            and digest(html) == bundle.manifest.payload.index
            and (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
            == (named.st_dev, named.st_ino, named.st_size, named.st_mtime_ns)
        )

    def confirmed(self, action: Action, run: Run, bundle: Bundle) -> bool:
        require(observed_engine() == run.plan.engine, "unverified_engine")
        if action != "stage":
            require(self.data_unchanged(run), "data_service_recreated")
        if action == "rollback":
            path = self.store.runs / (run.id + "-rollback.json")
            if not path.is_file() or Path(self.target.gate).exists():
                return False
            proof = json.loads(path.read_bytes())
            require(
                proof
                == {
                    "release": bundle.manifest.release,
                    "index": bundle.manifest.payload.index,
                    "config": bundle.oci.config,
                    "runtimeIdentity": bundle.manifest.runtime_identity.data(),
                },
                "rollback_tuple",
            )
            self._readiness(ROLES, bundle, 30, renew=False)
            return (
                file_hash(Path(self.target.static) / "index.html") == bundle.manifest.payload.index
            )
        if action == "stage":
            root = self.store.root / "bundles" / bundle.manifest.release[7:]
            require(Bundle.open(root).manifest == bundle.manifest, "stage_manifest")
            proof = attest(
                bundle.oci,
                bundle.manifest.payload.source,
                bundle.manifest.payload.identity,
                bundle.manifest.archive,
                run.plan.deadlines.transfer,
            )
            require(
                proof.runtime_identity == run.plan.runtime_identity
                and proof.engine == run.plan.engine,
                "runtime_plan",
            )
            for item in bundle.manifest.payload.files:
                if item.path != "index.html":
                    require(
                        file_hash(Path(self.target.static) / item.path) == item.sha256,
                        "staged_asset",
                    )
            return (
                self.store.root / "overrides" / (bundle.manifest.release[7:] + ".yaml")
            ).is_file()
        if action == "gate_on":
            proof = self.store.runs / (run.id + "-gate.json")
            return (
                Path(self.target.gate).exists()
                and proof.is_file()
                and json.loads(proof.read_bytes()).get("release") == bundle.manifest.release
            )
        if action == "stop":
            return self._stopped()
        if action == "migrate":
            return self.migration_observed(run.id, bundle)
        if action == "reset":
            return self.reset_observed(run, bundle)
        if action == "smoke":
            from scripts.release_lib.assets import AssetProof
            from scripts.release_lib.contracts import load_json

            proof = self.store.runs / (run.id + "-assets.json")
            if not proof.is_file() or not self._live_index(bundle):
                return False
            AssetProof.read(load_json(proof)).matches(
                bundle.manifest, (bundle.root / "frontend/index.html").read_bytes()
            )
        if action in ("workers", "bot", "smoke"):
            self._readiness(
                ("worker", "scheduler") if action == "workers" else ROLES,
                bundle,
                10,
                renew=False,
            )
            return True
        if action == "static":
            return (
                file_hash(Path(self.target.static) / "index.html") == bundle.manifest.payload.index
            )
        if action == "gate_off":
            proof = self.store.runs / (run.id + "-open.json")
            return (
                self._live_index(bundle)
                and not Path(self.target.gate).exists()
                and proof.is_file()
                and json.loads(proof.read_bytes())
                == {
                    "release": bundle.manifest.release,
                    "index": bundle.manifest.payload.index,
                    "auth": 401,
                }
            )
        return False

    def preflight(self, bundle: Bundle) -> None:
        from scripts.release_lib.preflight import disk

        current = self.store.current()
        require(
            current.target == self.target.id and current.active_run is None, "unfinished_current"
        )
        previous = self.store.bundle(current.release)
        self.store.retained_contracts(bundle.manifest.payload)
        attest(
            previous.oci,
            previous.manifest.payload.source,
            previous.manifest.payload.identity,
            previous.manifest.archive,
        )
        self._readiness(ROLES, previous, 120)
        bot_environment = dict(
            item.split("=", 1) for item in self.one("bot")["Config"]["Env"] if "=" in item
        )
        require(
            bot_environment.get("WEBHOOK_PATH", "/webhook") == self.target.webhook_path,
            "webhook_probe_path",
        )
        database = self.database()
        require(
            database.head in bundle.manifest.payload.predecessors
            and database.head in previous.manifest.payload.compatible_heads,
            "schema_predecessor",
        )
        histories = {h.head: h.fingerprint for h in bundle.manifest.payload.histories}
        require(
            previous.manifest.payload.schema_graph == histories.get(database.head),
            "migration_history_changed",
        )
        require(
            file_hash(Path(self.target.static) / "index.html") == previous.manifest.payload.index,
            "previous_pair_unknown",
        )
        require(
            previous.manifest.payload.intent_protocol
            == bundle.manifest.payload.intent_protocol
            == 1,
            "intent_compatibility",
        )
        actual_root = (
            readonly(["docker", "info", "--format", "{{.DockerRootDir}}"]).decode().strip()
        )
        require(
            Path(actual_root).resolve() == Path(self.target.docker_root).resolve(),
            "docker_root_changed",
        )
        require(self.inventory() == current.inventory, "inventory_changed")
        from scripts.release_lib.compose import validate

        validate(self.base, bundle, self.store.root / "bundles" / bundle.manifest.release[7:])
        require(
            Path(self.target.gate).parent.is_dir() and not Path(self.target.gate).exists(),
            "gate_state",
        )
        if self.target.nginx_container is None:
            readonly(["nginx", "-t", "-c", self.target.nginx_config])
        else:
            item = json.loads(readonly(["docker", "inspect", self.target.nginx_container]))[0]
            require(
                item["Config"]["Labels"].get("ww.release.target") == self.target.id,
                "nginx_ownership",
            )
            readonly(["docker", "exec", item["Id"], "nginx", "-t"])
        disk(bundle, (bundle.root, self.store.root, Path(self.target.static), Path(actual_root)))

    def data_unchanged(self, run: Run) -> bool:
        path = self.store.runs / (run.id + "-data.json")
        if not path.exists():
            return False
        before = json.loads(path.read_bytes())
        return all(self.one(s)["Id"] == before[s] for s in ("postgres", "redis"))

    def rollback(self, run: Run, previous: Bundle) -> None:
        from scripts.release_lib.smoke import Smoke

        current = self.store.current()
        attest(
            previous.oci,
            previous.manifest.payload.source,
            previous.manifest.payload.identity,
            previous.manifest.archive,
        )
        require(
            current.active_run == run.id and previous.manifest.release == run.plan.previous,
            "rollback_identity",
        )
        require(
            self.database().head in previous.manifest.payload.compatible_heads, "rollback_schema"
        )
        gate = Path(self.target.gate)
        if not gate.exists():
            set_gate(gate, True)
        runner = Runner(self.store, run.id)
        smoke = Smoke(self.target, previous, self.store, run.id + "_rollback")
        smoke.maintenance()
        for role in ROLES:
            runner.execute(
                [*self.base, "stop", "--timeout", str(run.plan.deadlines.stop), role],
                "rollback_stop_" + role,
                run.plan.deadlines.stop + 5,
            )
        require(self._stopped(), "writers_alive")
        if previous.manifest.payload.freshness_writer == 0:
            self.store.update_current(dataclasses.replace(self.store.current(), tainted=True))
        elif self.store.current().tainted:
            self._schema_container(run, previous, "rollback_reset", "invalidate-freshness")
            self.store.update_current(dataclasses.replace(self.store.current(), tainted=False))
        for roles in (("worker", "scheduler"), ("bot",)):
            runner.execute(
                [
                    *self.compose(previous),
                    "up",
                    "-d",
                    "--no-deps",
                    "--no-build",
                    "--pull",
                    "never",
                    *roles,
                ],
                "rollback_start_" + roles[0],
                run.plan.deadlines.stop,
            )
            self._readiness(roles, previous, run.plan.deadlines.smoke)
        self._assets(previous, activate=True)
        smoke.assets()
        set_gate(gate, False)
        try:
            smoke.opened()
        except BaseException:
            set_gate(gate, True)
            raise
        require(self.data_unchanged(run), "data_service_recreated")
        atomic(
            self.store.runs / (run.id + "-rollback.json"),
            {
                "release": previous.manifest.release,
                "index": previous.manifest.payload.index,
                "config": previous.oci.config,
                "runtimeIdentity": previous.manifest.runtime_identity.data(),
            },
        )
