"""Closed typed control records. Hashes are identities, not signatures/authorization."""

from __future__ import annotations

import dataclasses
import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from types import UnionType
from typing import Literal, TypeVar, Union, get_args, get_origin, get_type_hints

MAX_JSON = 16 * 1024 * 1024
T = TypeVar("T", bound="Record")
HEX = re.compile(r"[0-9a-f]{64}\Z")
SHA = re.compile(r"[0-9a-f]{40}\Z")


class ReleaseError(ValueError):
    """Stable stage code; never include subprocess/env/SQL/provider payload."""

    probe_observation: dict[str, object] | None = None
    role_observations: list[dict[str, object]] | None = None


def require(condition: bool, code: str) -> None:
    if not condition:
        raise ReleaseError(code)


def digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def canonical(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("ascii")


def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        require(key not in result, "duplicate_key")
        result[key] = value
    return result


def probe_packet(raw: bytes) -> dict:
    require(len(raw) <= 4096, "probe_protocol")
    try:
        value = json.loads(
            raw,
            object_pairs_hook=unique,
            parse_constant=lambda _: (_ for _ in ()).throw(ReleaseError("probe_protocol")),
        )
    except (UnicodeError, ValueError, RecursionError) as error:
        raise ReleaseError("probe_protocol") from error
    require(isinstance(value, dict), "probe_protocol")
    return value


def load_json(path: Path) -> object:
    require(
        path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX_JSON,
        "invalid_record_file",
    )
    try:
        return json.loads(
            path.read_bytes(),
            object_pairs_hook=unique,
            parse_constant=lambda _: (_ for _ in ()).throw(ReleaseError("nonfinite")),
        )
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ReleaseError("invalid_json") from exc


def timestamp(value: str) -> datetime:
    require(
        bool(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)", value)),
        "invalid_timestamp",
    )
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ReleaseError("invalid_timestamp") from exc
    require(result.utcoffset() is not None, "invalid_timestamp")
    return result


def utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def hash_value(value: str) -> None:
    require(value.startswith("sha256:") and bool(HEX.fullmatch(value[7:])), "invalid_digest")


def source_sha(value: str) -> None:
    require(bool(SHA.fullmatch(value)), "invalid_source")


def relative(value: str) -> str:
    require(0 < len(value) <= 240 and value.isascii(), "unsafe_path")
    parts = PurePosixPath(value).parts
    require(
        not value.startswith("/")
        and "\\" not in value
        and ":" not in value
        and "\0" not in value
        and value == "/".join(parts)
        and all(
            p not in ("", ".", "..")
            and not p.endswith((".", " "))
            and p.split(".")[0].upper()
            not in {
                "CON",
                "PRN",
                "AUX",
                "NUL",
                *(f"COM{i}" for i in range(10)),
                *(f"LPT{i}" for i in range(10)),
            }
            for p in parts
        ),
        "unsafe_path",
    )
    return value


def _read(annotation: object, value: object) -> object:
    origin, args = get_origin(annotation), get_args(annotation)
    if origin is Literal:
        require(
            type(value) in (str, int) and any(type(value) is type(v) and value == v for v in args),
            "invalid_literal",
        )
        return value
    if origin in (UnionType, Union):
        for candidate in args:
            try:
                return _read(candidate, value)
            except ReleaseError:
                pass
        raise ReleaseError("invalid_union")
    if annotation is type(None):
        require(value is None, "invalid_null")
        return None
    if origin is tuple:
        require(isinstance(value, list) and len(value) <= 8192, "invalid_list")
        return tuple(_read(args[0], item) for item in value)
    if isinstance(annotation, type) and issubclass(annotation, Record):
        return annotation.read(value)
    require(annotation in (str, int, bool) and type(value) is annotation, "invalid_type")
    if isinstance(value, str):
        require(len(value) <= 4096 and "\0" not in value, "invalid_string")
    if isinstance(value, int) and not isinstance(value, bool):
        require(0 <= value <= 64 * 1024**3, "invalid_integer")
    return value


@dataclasses.dataclass(frozen=True)
class Record:
    @classmethod
    def read(cls: type[T], value: object) -> T:
        require(isinstance(value, dict), "invalid_object")
        kinds = get_type_hints(cls)
        names = {f.name: f.metadata.get("wire", f.name) for f in dataclasses.fields(cls)}
        require(set(value) == set(names.values()), "record_fields")
        result = cls(**{name: _read(kind, value[names[name]]) for name, kind in kinds.items()})
        result.validate()
        return result

    def validate(self) -> None:
        pass

    def data(self) -> dict[str, object]:
        def encode(value: object) -> object:
            if isinstance(value, Record):
                return {
                    f.metadata.get("wire", f.name): encode(getattr(value, f.name))
                    for f in dataclasses.fields(value)
                }
            if isinstance(value, tuple | list):
                return [encode(item) for item in value]
            return value

        return {
            f.metadata.get("wire", f.name): encode(getattr(self, f.name))
            for f in dataclasses.fields(self)
        }


@dataclasses.dataclass(frozen=True)
class ProbeNegative(Record):
    ready: bool
    stage: Literal["starting", "busy", "managed_probe"]

    def validate(self) -> None:
        require(self.ready is False, "probe_protocol")

    @classmethod
    def packet(cls, raw: bytes, status: int) -> ProbeNegative:
        require(status in (1, 2), "probe_protocol")
        value = cls.read(probe_packet(raw))
        require(status == 1 or value.stage == "managed_probe", "probe_protocol")
        return value


@dataclasses.dataclass(frozen=True)
class ProbeSnapshot(Record):
    ready: bool
    role: Literal["bot", "worker", "scheduler"]
    pid: int
    start: str
    nonce: str
    source: str
    payload: str
    release: str
    health_key: str | None
    schema: str
    profile: Literal["ww-intents1-freshness1"]
    ttl: int | None

    def validate(self) -> None:
        require(
            self.ready is True and self.pid > 0 and ":" in self.start and bool(self.schema),
            "probe_protocol",
        )
        require(bool(re.fullmatch(r"[0-9a-f]{32}", self.nonce)), "probe_protocol")
        source_sha(self.source)
        hash_value(self.payload)
        hash_value(self.release)
        if self.role == "bot":
            require(self.health_key is None and self.ttl is None, "probe_protocol")
        else:
            require(
                self.health_key == f"ww:release:{self.release}:{self.role}:{self.nonce}"
                and self.ttl is not None
                and 0 < self.ttl <= 6000,
                "probe_protocol",
            )


@dataclasses.dataclass(frozen=True)
class ChartProof(Record):
    """Owned synthetic first-use oracle; not a shipping delivery receipt."""

    version: Literal[1]
    job: str
    queue: Literal["arq:queue"]
    cold: bool
    timeout_ms: int
    elapsed_ms: int
    completed: int
    failed: int
    photos: int
    png_format: Literal["PNG"]
    png_sha256: str
    png_bytes: int
    width: int
    height: int
    chat: Literal[-100123]
    caption: str

    def validate(self) -> None:
        require(bool(re.fullmatch(r"ww-chart-[0-9a-f]{32}", self.job)), "chart_job")

        require(
            self.cold is True and self.timeout_ms == 60000 and 0 < self.elapsed_ms <= 60000,
            "chart_first_use_budget",
        )
        require(self.completed == 1 and self.failed == 0 and self.photos == 1, "chart_send")
        require(
            1000 <= self.png_bytes <= 16 * 1024**2
            and 1000 <= self.width <= 4096
            and 700 <= self.height <= 4096,
            "chart_normal_png",
        )
        hash_value(self.png_sha256)
        require(
            self.chat == -100123 and self.caption == "📈 Daily graphs (last 14 days, 21:00 MSK)",
            "chart_expected_send",
        )


@dataclasses.dataclass(frozen=True)
class File(Record):
    path: str
    size: int
    sha256: str
    mime: Literal["html", "javascript", "css", "font", "binary"]

    def validate(self) -> None:
        relative(self.path)
        hash_value(self.sha256)


@dataclasses.dataclass(frozen=True)
class Toolchain(Record):
    python: str
    node: str
    npm: str
    uv: str
    buildx: str
    platform: str
    bases: tuple[str, ...]

    def validate(self) -> None:
        require(
            bool(re.fullmatch(r"3\.12\.\d+", self.python))
            and bool(re.fullmatch(r"v?22\.\d+\.\d+", self.node)),
            "toolchain",
        )
        require(self.platform in ("linux/amd64", "linux/arm64") and bool(self.bases), "platform")
        for value in self.bases:
            hash_value(value)
        require(
            all(
                v and v not in ("unknown", "dev", "exact") for v in (self.npm, self.uv, self.buildx)
            ),
            "toolchain",
        )


@dataclasses.dataclass(frozen=True)
class Frontend(Record):
    source: str
    index: str
    contract: Literal["webapp-v1"]
    evidence: str

    @staticmethod
    def validate_evidence(evidence: str) -> None:
        require(
            evidence.startswith("https://github.com/nmetluk/whois-watcher/"),
            "contract_evidence",
        )

    def validate(self) -> None:
        source_sha(self.source)
        hash_value(self.index)
        self.validate_evidence(self.evidence)


@dataclasses.dataclass(frozen=True)
class History(Record):
    head: str
    fingerprint: str

    def validate(self) -> None:
        hash_value(self.fingerprint)
        require(bool(re.fullmatch(r"[a-zA-Z0-9_]{1,64}", self.head)), "schema_head")


@dataclasses.dataclass(frozen=True)
class Payload(Record):
    format: Literal[1]
    source: str
    uv_lock: str
    node_lock: str
    schema_head: str
    schema_graph: str
    predecessors: tuple[str, ...]
    compatible_heads: tuple[str, ...]
    histories: tuple[History, ...]
    profile: Literal["ww-intents1-freshness1"]
    files: tuple[File, ...]
    retained: tuple[Frontend, ...]
    intent_protocol: Literal[1]
    freshness_reader: Literal[0, 1]
    freshness_writer: Literal[0, 1]
    probe: Literal[1]
    runtime_adapter: Literal["docker-containerd-platform-manifest-v1"]

    def validate(self) -> None:
        source_sha(self.source)
        for value in (self.uv_lock, self.node_lock, self.schema_graph):
            hash_value(value)
        require(
            bool(self.files) and bool(self.retained) and bool(self.predecessors), "empty_inventory"
        )
        names = [f.path.casefold() for f in self.files]
        require(len(names) == len(set(names)) and "index.html" in names, "inventory_collision")
        require(sum(f.size for f in self.files) <= 1024**3, "static_cap")
        require(bool(re.fullmatch(r"[a-zA-Z0-9_]{1,64}", self.schema_head)), "schema_head")
        require(
            all(re.fullmatch(r"[a-zA-Z0-9_]{1,64}", v) for v in self.predecessors), "schema_head"
        )
        require(
            {h.head for h in self.histories} == set(self.predecessors)
            and len(self.histories) == len(self.predecessors),
            "history_binding",
        )
        require(self.compatible_heads == (self.schema_head,), "application_compatibility")
        require(self.freshness_reader == self.freshness_writer, "mixed_freshness")
        current = next(f for f in self.files if f.path == "index.html")
        require(
            any(f.source == self.source and f.index == current.sha256 for f in self.retained),
            "retained_current",
        )

    @property
    def identity(self) -> str:
        return digest(canonical(self.data()))

    @property
    def index(self) -> str:
        return next(f.sha256 for f in self.files if f.path == "index.html")

    def retains(self, previous: Payload) -> None:
        require(set(previous.retained) <= set(self.retained), "retained_contract_missing")


ADAPTER = "docker-containerd-platform-manifest-v1"


@dataclasses.dataclass(frozen=True)
class RuntimeIdentity(Record):
    adapter: Literal["docker-containerd-platform-manifest-v1"]
    id: str

    def validate(self) -> None:
        hash_value(self.id)


@dataclasses.dataclass(frozen=True)
class EngineObservation(Record):
    version: str
    api: str
    minimum_api: str
    build: str
    store: Literal["io.containerd.snapshotter.v1"]
    os: Literal["linux"]
    architecture: str
    rootless: bool

    def validate(self) -> None:
        require(
            all(
                v and v not in ("unknown", "dev")
                for v in (self.version, self.api, self.minimum_api, self.build)
            ),
            "engine_provenance",
        )
        require(self.architecture in ("amd64", "arm64"), "engine_platform")


@dataclasses.dataclass(frozen=True)
class ImageProof(Record):
    runtime_identity: RuntimeIdentity = dataclasses.field(metadata={"wire": "runtimeIdentity"})
    manifest: str
    config: str
    archive: str
    source: str
    payload: str
    platform: str
    engine: EngineObservation
    readback: str
    readback_size: int

    def validate(self) -> None:
        require(self.runtime_identity.id == self.manifest, "runtime_identity")
        for value in (self.manifest, self.config, self.archive, self.payload, self.readback):
            hash_value(value)
        source_sha(self.source)
        require(0 < self.readback_size <= 16 * 1024**3, "readback_cap")
        require(self.platform in ("linux/amd64", "linux/arm64"), "platform")


@dataclasses.dataclass(frozen=True)
class Manifest(Record):
    format: Literal[1]
    payload: Payload
    toolchain: Toolchain
    archive: str
    archive_size: int
    unpacked_size: int
    oci_manifest: str
    image_config: str
    provenance: str
    built_at: str
    release: str
    runtime_identity: RuntimeIdentity = dataclasses.field(metadata={"wire": "runtimeIdentity"})
    oci_manifest_size: int

    def validate(self) -> None:
        for value in (
            self.archive,
            self.oci_manifest,
            self.image_config,
            self.provenance,
            self.release,
        ):
            hash_value(value)
        require(
            self.runtime_identity.id == self.oci_manifest
            and self.runtime_identity.adapter == self.payload.runtime_adapter,
            "runtime_identity",
        )
        require(0 < self.oci_manifest_size <= MAX_JSON, "oci_manifest_size")
        timestamp(self.built_at)
        require(
            0 < self.archive_size <= 16 * 1024**3 and 0 <= self.unpacked_size <= 32 * 1024**3,
            "image_cap",
        )
        require(self.release == self.identity, "release_identity")

    @property
    def identity(self) -> str:
        value = self.data()
        value.pop("release")
        value.pop("built_at")
        return digest(canonical(value))


@dataclasses.dataclass(frozen=True)
class RoleProof(Record):
    role: Literal["bot", "worker", "scheduler"]
    container: str
    runtime_identity: RuntimeIdentity = dataclasses.field(metadata={"wire": "runtimeIdentity"})
    release: str
    payload: str
    source: str
    schema: str
    profile: Literal["ww-intents1-freshness1"]
    pid: int
    start: str
    nonce: str
    health_key: str | None
    ttl: int | None
    heartbeat_renewed: bool
    ready: bool

    def validate(self) -> None:
        require(bool(HEX.fullmatch(self.container)), "role_container")
        for value in (self.release, self.payload):
            hash_value(value)
        source_sha(self.source)
        require(self.ready is True and self.pid > 0 and bool(self.schema), "role_readiness")
        require(
            bool(re.fullmatch(r"[0-9a-f-]{36}:[0-9]+", self.start))
            and bool(re.fullmatch(r"[0-9a-f]{32}", self.nonce)),
            "role_process",
        )
        if self.role == "bot":
            require(
                self.health_key is None and self.ttl is None and not self.heartbeat_renewed,
                "role_heartbeat",
            )
        else:
            require(
                self.health_key == f"ww:release:{self.release}:{self.role}:{self.nonce}"
                and self.ttl is not None
                and 0 < self.ttl <= 6000
                and self.heartbeat_renewed,
                "role_heartbeat",
            )


@dataclasses.dataclass(frozen=True)
class Verification(Record):
    format: Literal[1]
    release: str
    payload: str
    archive: str
    index: str
    platform: str
    profile: str
    control_source: str
    target: str
    completed: str
    results: tuple[str, ...]
    runtime_identity: RuntimeIdentity = dataclasses.field(metadata={"wire": "runtimeIdentity"})
    image_proof: ImageProof
    roles: tuple[RoleProof, ...]
    database: Database
    schema_profile: str

    def validate(self) -> None:
        for value in (self.release, self.payload, self.archive, self.index):
            hash_value(value)
        source_sha(self.control_source)
        timestamp(self.completed)
        require(
            self.results == ("oci", "compose", "nginx", "schema", "roles", "recovery"),
            "verification_results",
        )
        require(bool(self.target), "verification_target")
        from scripts.release_lib.schema import PROFILE_DIGEST

        require(self.schema_profile == PROFILE_DIGEST, "verification_schema")
        require(
            tuple(role.role for role in self.roles) == ("bot", "worker", "scheduler"),
            "verification_roles",
        )
        require(len({role.container for role in self.roles}) == 3, "verification_roles")
        require(
            len({role.health_key for role in self.roles if role.role != "bot"}) == 2,
            "verification_roles",
        )
        for role in self.roles:
            role.validate()
            require(
                role.runtime_identity == self.runtime_identity
                and (role.release, role.payload, role.source, role.profile, role.schema)
                == (
                    self.release,
                    self.payload,
                    self.image_proof.source,
                    self.profile,
                    self.database.head,
                ),
                "verification_role_binding",
            )
        require(
            self.runtime_identity == self.image_proof.runtime_identity
            and self.image_proof.archive == self.archive
            and self.image_proof.platform == self.platform
            and self.image_proof.payload == self.payload,
            "verification_image",
        )

    def matches(self, manifest: Manifest, control: str) -> None:
        require(self.database.head == manifest.payload.schema_head, "verification_schema")
        require(
            self.runtime_identity == manifest.runtime_identity
            and self.image_proof.config == manifest.image_config
            and self.image_proof.source == manifest.payload.source,
            "verification_runtime",
        )
        require(
            (
                self.release,
                self.payload,
                self.archive,
                self.index,
                self.platform,
                self.profile,
                self.control_source,
            )
            == (
                manifest.release,
                manifest.payload.identity,
                manifest.archive,
                manifest.payload.index,
                manifest.toolchain.platform,
                manifest.payload.profile,
                control,
            ),
            "verification_binding",
        )


@dataclasses.dataclass(frozen=True)
class Database(Record):
    cluster: str
    name: str
    head: str

    def validate(self) -> None:
        require(self.cluster.isdigit() and bool(self.name) and bool(self.head), "database_identity")


@dataclasses.dataclass(frozen=True)
class ProbeMetadata(Record):
    database: Database
    fingerprint: str
    cleared: bool

    def validate(self) -> None:
        hash_value(self.fingerprint)

    def matches(self, database: Database) -> None:
        from scripts.release_lib.schema import PROFILE_DIGEST

        require(
            self.database == database and self.fingerprint == PROFILE_DIGEST,
            "schema_profile",
        )


@dataclasses.dataclass(frozen=True)
class Backup(Record):
    format: Literal[1]
    plan: str
    run: str
    database: Database
    previous: str
    path: str
    sha256: str
    size: int
    started: str
    completed: str
    toc: str
    operation: str
    tool: str
    command: Literal["pg_dump-custom"]

    def validate(self) -> None:
        for value in (self.plan, self.previous, self.sha256, self.toc):
            hash_value(value)
        require(
            self.size > 0 and timestamp(self.started) <= timestamp(self.completed),
            "backup_identity",
        )
        require(bool(self.path) and bool(self.run), "backup_identity")
        require(
            bool(HEX.fullmatch(self.operation))
            and bool(re.fullmatch(r"pg_dump \(PostgreSQL\) 16\.[^\r\n]{1,80}", self.tool)),
            "backup_operation",
        )


@dataclasses.dataclass(frozen=True)
class Deadlines(Record):
    build: int
    transfer: int
    backup: int
    migration: int
    stop: int
    smoke: int

    def validate(self) -> None:
        require(all(0 < v <= 3600 for v in dataclasses.astuple(self)), "deadline")


@dataclasses.dataclass(frozen=True)
class Plan(Record):
    format: Literal[1]
    release: str
    target: str
    previous: str
    database: Database
    inventory: str
    verification: str
    control_source: str
    deadlines: Deadlines
    runtime_identity: RuntimeIdentity = dataclasses.field(metadata={"wire": "runtimeIdentity"})
    engine: EngineObservation

    def validate(self) -> None:
        for value in (self.release, self.previous, self.inventory, self.verification):
            hash_value(value)
        source_sha(self.control_source)
        require(bool(self.target), "target")

    @property
    def identity(self) -> str:
        return digest(canonical(self.data()))
